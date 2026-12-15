# Real-time pointing model: framing (no mission plan computed in advance)

Asked by the user on 13 December 2026 (translated): "work on a real-time model able to compute the pointings to play
without knowing the course of the mission in advance (if the player turns the ship or changes its orbit, it cannot be
computed in advance...)". This file frames that model. **Nothing here is decided and no code was changed**: the
measurements below were made with scratch scripts on the existing code (main PC, 13 December 2026), section 6 lists
every value that needs the user's choice ([D] = Claude's proposal).

Status (14 December 2026): sections 1-7 are the framing of 13 December 2026 as it was written. RT-1 to RT-6b have
since been built (sections 8-13, the user's decisions recorded in each; code in `radar/rt/`, `radar/loop/replan.py`,
`radar/loop/fastengine.py`, `radar/loop/fastsched.py`, `radar/loop/player.py`, `sim/radar_run.py`, the Player's
`ui/common/sim_view.py`; settings under `[tool.display.rt]` of `radar_system.toml`, outside the values stamp,
MODEL_VERSION unchanged). Every `tool.display.rt` value is status V except the five reuse thresholds of RT-3 / RT-4,
still [D]: `sky_body_reuse_deg`, `sky_body_reuse_dist_pct`, `sky_closing_reuse_mps`, `relief_reuse_deg`,
`relief_reuse_range_pct` (9.4 #34). The two quick wins of section 7 are done. The named tests of `tests/test_rt.py`
were first run in the full test pass of 14 December 2026 (on bbf2bc3, RT-6b included): five failed (rt30 background
sky, three rt5, rt6 scan laid again; `project/MVP_progress.toml` RT-4 / RT-5 / RT-6, to look at). Next RT-7.

Decisions already taken that this framing respects:

- planner faster than RULES LIGHT, for an approximate optimisation in real time (user, 13 December 2026);
- the play within +/-10 % of the exact calculation (resources per face), a verdict OK -> NOK flagged (RMPv2 T6, LIGHT
  decision 2); the exact calculation is a slice at T = x from the real-time model's state at T = x - 1, never a
  supposed population (Decision_journal, 9 December 2026);
- just-need allocation, shedding P5 then P4, never P1; tracks outlive the search volumes (domain of interest);
- play up to x100, the pace slowing and saying so rather than lowering fidelity (RMPv2 T3, T4);
- the radar never knows Truth: it receives its own navigation and the sky in the ship frame from the simulator
  (`RadarInputs.nav`, `nav_many`, `truth/engine.mission_at`), never the threats' positions;
- one fictional ship, performance target a current PC (no embedded target).

## 1. The problem

Today the play executes **plans**: a plan sizes, for one instant, each volume's waveform per 1-deg scan bin, its beam
spacing, its frequency, its lattice of pointings per face and the loads per face. The play reads it through look
tables and scan orders. When the ship turns or its orbit changes, the plan of that instant must be computed again:

| How the play gets its plans now | Where | Cost per plan | Usable in the final game? |
|---|---|---|---|
| Mission plans: every plan computed before the play at the instants found on the scenario (start, 2 deg turn, body moved 2 deg, body in / out of a volume, at most every 60 s) | `sim/mission_plans.py`, `radar/loop/replan.PrecomputedPlans` | REFERENCE 418-611 s per instant on TEST_MOON_RV_ATTACK (75 min for 10 instants), RULES STANDARD 24-451 s, RULES LIGHT ~38 s each (381 s for 10) | **No**: the instants and the geometry are those of a scenario known in advance |
| Online re-planning: RULES LIGHT in a background process every 60 s or after a 2 deg turn | `radar/loop/replan.BackgroundReplanner` | 25-30 s per warm re-plan on TEST_MOON_RV_ATTACK, 68 s cold (measured 13 December 2026, section 2.5; 19-22 s on 11 December) | **Only at x1 and slowly**: at x100 a 20 s plan arrives 2000 s of scenario late |

The final game cannot know the instants or the attitudes in advance: the player turns the ship and burns when he
wants. The pointings (which positions of which volume, on which face, with which waveform, at which revisit) must
follow the live state within the play's own time budget.

### 1.1 What depends on precomputation today

| Artefact | Built by | Built from | Used by | Depends on attitude / orbit? |
|---|---|---|---|---|
| Plan (result + `_plan` per volume: frequency, spacing, waveform / pulse scale / Pfa / range per scan bin, positions per bin, loads per face, statuses, relief, margin reuse) | `radar/plan/optimizer.run` (EXACT), `radar/estimate/rules.plan` (RULES, LIGHT) | the mission at t: volumes resolved in the ship frame (`radar/rf/frames.resolve`), sky, environment | everything below; the verdicts; the Player's data | yes, through the volumes' place on the faces, the sky and the surfaces |
| Scans: per volume and face, the lattice of pointings in (u, v), their scan order, dwell times, 3 lattice shifts | `radar/loop/schedule.scans_of` -> `radar/plan/scanorder.sector_scan` | plan + volume mask in the ship frame + sky "keep" mask (cells blinded by a body) | `radar/loop/fastsched.FastScheduler` (dwell sources) | yes (mask on the faces, blinded cells) |
| Look tables: per volume and scan bin, SNR at the bin's range, samples, threshold, Pfa, straddles | `radar/loop/tables.build` (`montecarlo.bin_model`) | plan (`_plan` per bin) | `radar/loop/outcome.py` (every look's SNR and decision) | only through the plan (the sky is inside `x_avail_db`); **the scan bin itself is face-agnostic** |
| Flight table (per volume: the alternatives the optimiser evaluated) | `optimizer._flight_table` | the search of the exact | analysis only | yes |
| Cost table (energy per position on a grid range x RCS x speed x scan angle) | `tools/gen_cost_table.py` -> `radar/estimate/cost_table.json` | radar configuration only | fast estimate (live preview of the preparation) | **no** |
| Cost profile per volume (energy per position per scan angle with the volume's own laws) | `radar/estimate/cost_profile.compute` | the volume's requirement only ("does not depend on where the volume lies") | fast estimate | **no** |
| Detection tables (Pd curves, required SNR, GLRT loss) | `radar/rf/detection._steady_curve` (LIGHT lever 1, `cache/radar/rf/pd/`) | mathematics + radar configuration | every planner | **no** |
| Lattice counts per face, swept cells and step | `optimizer._face_lattice_counts` (LRU) | mask on the face + lattice step | every planner | yes (cache keyed by the swept cells) |
| Sky rise per body (lever a) | `radar/rf/sky._body_rise_reused` | body direction / radius in the ship frame | LIGHT re-plans | yes (reused within 0.5 deg / 2 %) |
| Ku tracking budget per volume (track brackets, confirmation margins) | `radar/track/tracking.budget` | plan + volume + surfaces | the plan's Ku loads; since gap F the tracks are **real tasks in the play** (Tracking_domain_specification 6.4 point 9): the budget is now a sizing figure, not what the play executes | weakly (clutter of surfaces) |

Already live in the play, with no precomputation: the rotation of each look of a volume tied to another frame into
the ship frame at its transmit instant (`radar/loop/pointing.Pointer.turn`, gap A1, 1.2 ms per scenario second on
TEST_MOON_RV_ATTACK with `nav_many`), the waveform taken at the true scan angle (A2), the looks turned beyond the scan limit
counted as lost (A3 handover not done; done since RT-5, section 11), the confirmations and tracks as real tasks (gaps E, F), the face heat and its
P5 / P4 shedding (`schedule.FaceThermal`), the live load meter (`radar/loop/live_load.py`, measuring only).

## 2. Costs measured (13 December 2026, main PC, scratch scripts, one at a time)

Scripts kept in the session scratchpad (not in the repository): `rt_rv_costs.py`, `rt_rv_diff.py`,
`rt_moon_costs.py`, `rt_light_rv.py`.

### 2.1 TEST_MOON_RV_ATTACK: ten REFERENCE plans that are one plan

The ten REFERENCE mission plans of TEST_MOON_RV_ATTACK (set `exact_af90c232b85fb46f_29244bde`, 13 December 2026), compared field
by field with the plan of t = 0:

| Instant | Why | Computing time | Waveform per bin | Range per bin | Positions per bin | Max face time / energy |
|---|---|---|---|---|---|---|
| 0 | start | 611 s | - | - | - | 0.00510 / 0.00350 |
| 60-497 (9 instants, one after the 2.7 deg/s turn at 251-256 s) | period, attitude | 418-457 s each | identical | within 1e-8 (S01), 4e-5 (S02) relative | identical | identical to 5 digits |

TEST_MOON_RV_ATTACK's volumes are a whole sphere in the inertial frame (S01) and a cap tied to the ship (S02); the ship keeps
the Moon fixed in its frame (0.000 deg); the Sun moves but is far from any beam that matters. The plan is therefore
**invariant**: 75 minutes of REFERENCE calculation, and ~6 min of RULES LIGHT, gave ten copies of one plan. This is
the case the real-time model must not pay for.

### 2.2 The play-side artefacts of one plan (TEST_MOON_RV_ATTACK, t = 257 s)

| Piece | Cold process | Warm |
|---|---|---|
| `mission_for_replay` (frames resolved) | 0.011 s | 0.009 s |
| `scans_of` (scan order, 3 shifts, 1 volume x 4 faces, 770 pointings per face) | **19.6 s** | 17.7 s |
| of which `sector_sky` (sky rise to get the "keep" mask of blinded cells) | 19.1 s (95 %), of which `_subsampled_rise` 16.4 s, `_near_sum` 8.3 s, `_disk_sum` 6.3 s | |
| blinded share found by that mask | **0** | |
| look tables `tables.build` | 0.78 s | 0.29 s |
| `FastScheduler` init with the scans given | 0.06 s | 0.08 s |

The ~20 s stop the user saw at each change of plan (spec MP, 11 December 2026) is almost entirely a sky computation
whose only use in the scan order is a mask that blinds nothing here.

### 2.3 TEST_MOON_VELOCITY_FRAME: what moves with the attitude and the orbit

Volumes: SP (ship frame, whole sphere, 800 km), S01-S03 (caps of 30, 45, 70 deg about the velocity, 15000 / 8000 /
4000 km). At the three instants measured each cap splits one quarter per face with the same positions (read: the ship holds
its velocity about its +Z axis, so these caps are in fact fixed in the ship frame in this scenario); the Moon moves in the ship frame (eps 0 -> -17 -> -27 deg, radius 44 -> 37 -> 27 deg).

| Piece (per instant) | Time |
|---|---|
| world side `mission_at(t)` (navigation + sky in the ship frame) | 7-8 ms |
| `frames.resolve` | 6-8 ms |
| volume mask + split into faces (per volume) | 12-19 ms |
| lattice counts per face and scan bin (per volume) | 64-308 ms first time, **8-15 ms** once the face lattice is cached |
| sky rise + keep mask `sector_sky`, SP (whole sphere, the Moon 27-44 deg in radius) | **22.5 s** (t = 0), 8.3 s (t = 3332) |
| `sector_sky`, caps S01 / S02 / S03 | 0.06-0.07 / 0.22-0.45 / 0.31-5.7 s |
| cost profile per volume (energy per position per scan angle, the volume's own laws; invariant) | 1.6-4.8 s, once |
| loading the scenario's run and navigation (once per session) | 6.0 s |

### 2.4 The planners, for reference

| Planner | Cost per plan | Source |
|---|---|---|
| REFERENCE (EXACT) | 418-611 s (TEST_MOON_RV_ATTACK, 2 volumes); 109-577 s on the test missions; 39-52 min TEST_MOON_BASIC (V6.44) | mission plan files; Radar_skeleton_gap_analysis 2.5; performance-risks |
| RULES STANDARD | 24-451 s | Rule_planner_specification 7.5 |
| RULES LIGHT | mission_example 21.6 s cold, 1.67 s warm (same mission); TEST_MOON_RV_ATTACK 108 s cold, then 19-22 s per re-plan with the sky reuse (lever a) on 11 December; 68 s cold, 25-30 s warm on 13 December (2.5) | Rule_planner_specification 8.9, 8.14 |
| Fast estimate | ~0.2 s per instant bare, 80-140 s with the relief on TEST_MOON_BASIC; energy within -12 / +6 % per face, time a lower bound | performance-risks, light-planner notes |

Where RULES LIGHT spends (spec 8.13-8.14): the Ku track-update budget (12-34 s), the sky noise rise (10-41 s near a
body), the search plans themselves under 1 s. Neither the track budget (tracks are real tasks in the play now) nor
the sky at full resolution belongs in a real-time loop.

### 2.5 RULES LIGHT now (V6.57.x, TEST_MOON_RV_ATTACK, one process, one worker)

The missions of three TEST_MOON_RV_ATTACK instants (from the REFERENCE plan files) planned in a row in one process
(`RADAR_MAX_WORKERS=1`, `rules.replan_reuse` as the play does):

| Instant | RULES LIGHT | Whole sky reused | Verdict | Max face time / energy (REFERENCE) |
|---|---|---|---|---|
| 257 s (first, cold process) | 68.4 s | no | OK | 0.00510 / 0.00350 (0.00510 / 0.00350) |
| 317 s | 30.2 s | no | OK | same |
| 377 s | 24.7 s | no | OK | same |

So 25-30 s per warm re-plan today for a plan that does not change, against 19-22 s on 11 December (the model grew
since: alignment bias, the 2050 power set, tracking). The whole-sky reuse never fires on TEST_MOON_RV_ATTACK (the Sun turns
1.7 deg / min in the ship frame); the per-body reuse takes the Moon again.

### 2.6 What the play itself costs (the budget the planner shares)

- Fast engine, S search only: x113 played, x162 headless on TEST_MOON_RV_ATTACK (9 December 2026, before confirmations and
  tracks); the confirmations, tracks, CMS and the 3D view now share the same interpreter.
- At x100, one wall second carries 100 s of scenario. A planner that runs once per scenario second must cost under
  ~1 ms to take 10 % of the CPU; one that runs every 10 s of scenario, under ~10 ms. **A planner of seconds can only
  run in the background and only matters at x1-x10.**

## 3. Three architectures

What can stay precomputed, by what it depends on:

| Depends on | Pieces | Where computed in the proposals |
|---|---|---|
| the radar configuration only | patterns, scan factor h(theta), lattice step per (frequency, spacing), detection tables, cost table, Ku waveforms of the track levels | preparation (already cached) |
| the volume's requirement only (range, RCS class, closing speed, revisit, criterion, Pfa budget, Ku confirmation mode) | **per scan bin**: the constructed waveform, its pulse scale, Pfa, energy and TX time per position, the look table row; the Ku confirmation mode and cost | preparation, once per volume (the cost profile already does it for the energy: 1.6-4.8 s) |
| the volume's own frame | its mask; for a volume tied to the ship, also its lattice and scan order | preparation for the ship-tied volumes; at the geometry update for the others |
| the attitude | the volumes' masks on the faces, positions per (face, scan bin), loads per face, the face that serves each pointing, overlaps (relief) between volumes of different frames, the bodies' place in the faces' (u, v) | live |
| the orbit | bodies' directions and apparent radii (sky), altitude (surface clutter, limb), velocity / rtn / limb frames, the domain of interest's content | live (the simulator gives them) |
| the play | tracks, confirmations, threats, heat | live (exists) |

### 3.1 Architecture A: volume library prepared once, geometry live ("library + live geometry")

Principle: the expensive part of a plan, the waveform per scan bin, does not depend on where the volume lies when the
sky is cold (the look tables are already face-agnostic, the cost profile already invariant). Prepare it once per
volume; at play time only count, rotate, scale and allocate.

- **Preparation** (when the operator edits the mission, in the background, no scenario needed): per volume and band,
  for each spacing of a short list (RULES LIGHT v2: 1.4, 2.0, 1.3) and each scan bin, the RULES LIGHT constructed
  waveform for a cold sky, with its energy, TX time and processing per position, Pfa by position bucket (factors of 2,
  as `cost_profile`), the look table row, the Ku confirmation mode. Estimated 2-15 s per volume (cost profile 1.6-4.8 s
  for one spacing; LIGHT's search plans < 1 s): a few minutes for a mission, against hours for mission plans.
- **Geometry update** (on triggers, section 3.4): mission at t from the world (7 ms), volumes resolved (6-8 ms),
  masks on the faces and positions per (face, scan bin) on the cached face lattices (8-15 ms per volume), relief of
  overlapping volumes of different frames.
- **Environment correction**: a hot direction (sky rise, surface clutter as a noise factor) raises the effective
  T_sys; at a fixed waveform the reach goes as T_sys^-1/4 (the model's own law, `_sky_and_env`), so the pulse scale
  of the bin is multiplied by the T_sys ratio up to the TRM buffer limit, then the next N of the library; cells above
  `sky.blind_rise_db` are blinded. Needs a fast sky / clutter model (section 3.5).
- **Allocation**: loads per face = sum over bins of positions x cost x pulse scale / revisit; the closed-form rule of
  RULES (`allocation.solve_greedy`: tiers, just need, P5 then P4 shed, never P1) and the margin reuse played
  (`radar/loop/plan.played`); the spacing per volume chosen live among the library's (energy-limited -> narrow,
  time-limited -> wide). Output in the plan's format, so the engine, the verdict and the Player take it unchanged.
- **Engine**: the look tables are read from the library (no rebuild); the FastScheduler's dwell sources replaced in
  place at a geometry update, the revisit phases kept (today a swap restarts the scans); per look, the pointing turned
  at its transmit instant (exists) and, beyond its face's scan limit, **handed to the face that sees it** (gap A3) with
  that face's bin of the same library.

Costs: preparation minutes per mission; geometry update ~30-80 ms for 4 volumes without the sky (measured parts),
allocation expected in milliseconds (closed form, to measure). Fidelity risks: (1) the cold-sky waveform plus pulse
scaling is exact for one pulse below the buffer limit, approximate when the hot sky forces another N or another
spacing; (2) the frequency stays the preparation's (a jammer appearing needs a new choice); (3) the eclipse share in
the look tables (`plan_eclipse_rho`) depends on the whole plan (small, to measure); (4) the relief between volumes of
different frames is redone live (its code is heavy: to measure, or limit it to the overlapping pairs). On TEST_MOON_RV_ATTACK
(2.1) it reproduces the REFERENCE plan's waveforms by construction where LIGHT already did (LIGHT v2 median x1.00
against the exact, 30 of 41 volumes within 10 %).

### 3.2 Architecture B: incremental RULES LIGHT, triggered, in the background ("incremental LIGHT")

Principle: keep the present chain (`rules.plan` kind LIGHT in `BackgroundReplanner`), make it incremental: only the
volumes whose inputs moved beyond thresholds (their mask on the faces, the bodies near them, a jammer) are planned
again, the others keep their result; warm start (frequency and spacing of the previous plan, one evaluation); no Ku
track budget in the re-plan (tracks are real); the sky by body reuse (lever a); scans and look tables of the
unchanged volumes kept.

Costs: per changed volume ~1-10 s (search plans < 1 s, sky 0.1-22 s near a body), the whole TEST_MOON_RV_ATTACK plan
25-30 s today (2.5). Fidelity: RULES LIGHT's (median x1.00, 90 % x1.29 against the exact). Risks: the latency (a plan seconds
to a minute after the turn; at x100 useless during manoeuvres), the many caches whose keys hold the geometry (the
lattice, sky and Ku caches did not carry over instants in 8.14), the swap that restarts the scans. **It is not faster
than RULES LIGHT; it is RULES LIGHT done less often.**

### 3.3 Architecture C: two speeds ("A live, B as a background refiner")

Principle: A is the real-time layer, always on, milliseconds; when the geometry stays stable long enough, B computes
in a background process the RULES LIGHT plan of the present instant for the volumes A judges worst (a hot sky, a
surface, a jammer, a volume short of its range) and **writes its waveforms into A's library** for that volume and
environment (never a swap of the whole engine). The exact slice stays the arbiter on demand.

Costs: A's, plus one background process (as `BackgroundReplanner` today). Fidelity: A's where the sky is cold, LIGHT's
where it is not, after a delay. Risks: two models to keep consistent; the refiner's output must stay valid when the
geometry moves again (keyed by environment, not by instant).

### 3.4 Triggers and rates (common to A and C)

Two layers, so that a fast turn never floods the planner:

1. **Per look** (microseconds, exact): every pointing turned at its instant (exists), handed over beyond the scan
   limit (to do; done by RT-5, 11.2 point 8), the waveform of its true scan bin (exists).
2. **Per geometry update** (milliseconds, rate-capped): on an attitude change since the last update, a body moved or
   resized, a body or jammer entering / leaving a volume, a change of the tracks' load on a face, at the latest a
   period; at most a fixed number per wall second (at x100 a 3 deg/s turn is 300 deg per wall second).

### 3.5 The live sky and clutter

The sky rise is the one piece that is neither invariant nor cheap at the present resolution (0.06-22.5 s per volume
near the Moon). Options for A and C, by order of effort:

1. **Quantised reuse** (lever a generalised): the rise per body and face kept for a body position quantised to
   0.5 deg and 2 % radius; computed in the background when a new key appears, the previous one used meanwhile.
2. **Coarse rise map per face**: the rise of `body_rise_k` is a convolution, in the face's (u, v), of the body disk by
   the azimuthal-mean pattern g(rho): one FFT per face, body and band on a (u, v) grid gives the whole face at once
   (S: about 0.25 lambda / D_env over [-1, 1], ~1024^2, tens of ms; Ku finer: the near zone direct, the far part on
   the grid). Accuracy against `body_rise_k` to measure (target: the 0.5 dB of C1).
3. **Keep mask without the rise**: the scan order needs only the blinded cells; a geometric test (beam within the body
   disk plus a margin of beamwidths) gives it in milliseconds and would already remove the 20 s of 2.2.

Surface clutter (volumes facing a body): the same scaling law, from a table per body and volume prepared once
(altitude, grazing angle, scan angle), to frame with the user.

## 4. Recommendation: C, built as A first

**A is the real-time pointing model; B is not one (it stays seconds per plan); C is A plus an optional refiner added
only where A misses the +/-10 %.** Reasons: the measured invariance (2.1: ten REFERENCE plans equal to 1e-4 on
TEST_MOON_RV_ATTACK), the pieces of A already measured in milliseconds (2.3), the look tables already face-agnostic, the per-look
rotation already exact; the only heavy live piece, the sky, has a cheap first answer (3.5 options 1 and 3).

The mission plans stay as an analysis and comparison tool (REFERENCE at chosen instants), no longer what the Player
plays by default.

## 5. Step plan (each step: purpose, inputs, outputs; framed with the user before coding, tests only with his OK)

| Step | Purpose | Inputs | Outputs |
|---|---|---|---|
| RT-0 | This framing; a manoeuvre test scenario (TEST_MOON_RV_ATTACK is invariant: it cannot show an attitude effect) | the user's answers to section 6 | decisions; a scenario with inertial and velocity volumes, a large turn and a burn |
| RT-1 | **Volume library**: the per-bin waveforms prepared once per volume (cold sky, the spacings of the list, Pfa by position bucket), with energy / TX time / processing per position, look table rows, Ku confirmation mode | the volume's requirement, the radar configuration (`optimizer.candidate_waveforms`, the LIGHT catalogue, `montecarlo.bin_model`) | `radar/rt/library.py` (name [D]); a file per volume keyed by its requirement and the parameter stamp; check: equal to the RULES LIGHT plan's per-bin waveforms of TEST_MOON_RV_ATTACK at t = 0 |
| RT-2 | **Live geometry**: volumes on the faces at t | mission at t (world), library | positions per (volume, face, scan bin), face shares, holes, overlaps; time per update measured (target section 6) |
| RT-3 | **Live environment, first cut**: keep mask by geometry (3.5 option 3) and the sky rise by quantised reuse (option 1) in a background thread; the T_sys ratio per (volume, face, bin) | sky in the ship frame, library | pulse scale / N per bin, blinded cells; error against `sector_sky` measured on TEST_MOON_VELOCITY_FRAME |
| RT-4 | **Live allocator**: loads per face, `solve_greedy`, margin reuse, spacing chosen live | RT-2, RT-3, mission tiers / priorities, ship power | a result in the plan's format (statuses, loads, revisits held); time per allocation measured |
| RT-5 | **Engine hot update**: the scheduler's dwell sources replaced in place (revisit phases kept), look tables from the library, face handover per look (A3) | RT-4 output, FastScheduler, Pointer | no restart at an update; lost-by-rotation replaced by handovers; played = headless kept |
| RT-6 | **Triggers and rate cap** in the play; the Player's default becomes the real-time model (mission plans and RULES LIGHT online kept as choices) | section 3.4 values | `radar/loop/replan.py` gains a real-time "planner"; the Player says which model plays |
| RT-7 | **Ablation against exact slices** at witness instants (TEST_MOON_RV_ATTACK, TEST_MOON_VELOCITY_FRAME, the manoeuvre scenario) and speed at x100 | exact slices from the live state (decision of 9 December) | gaps per face and dimension, verdicts; the user decides per dimension |
| RT-8 | **Refiner (C)**, only if RT-7 shows misses: RULES LIGHT on the worst volumes in the background, written into the library per environment | RT-7 findings | library entries per (volume, environment key) |
| RT-9 | Tests (user's OK), N3, documentation, version | | |

## 6. Values to decide (each a proposal [D])

| # | Variable | Proposal [D] |
|---|---|---|
| 1 | Attitude change that triggers a geometry update | 1 deg since the last update |
| 2 | Body moved / resized that triggers an update | 1 deg / 2 % (the mission plans use 2 deg) |
| 3 | Period of an update without any trigger | 10 s of scenario |
| 4 | Change of the tracks' load on a face that triggers an update | 10 % of the face's load |
| 5 | Most geometry updates per wall second (rate cap) | 20 |
| 6 | Time per geometry update + allocation (mean / worst) | 5 ms / 20 ms without the sky |
| 7 | Share of one core the planner may take at x100 | 10 % |
| 8 | Spacings kept in the library | 1.3, 1.4, 2.0 HPBW (RULES LIGHT v2) |
| 9 | Live choice of the spacing | the narrowest when the volume's faces are energy-limited, the widest when time-limited, else the preparation's |
| 10 | Frequency | the preparation's per volume; a new choice only for a jammer or an exclusion, in the background |
| 11 | Hot sky in the library | the scaling law (pulse scale x T_sys ratio) up to the buffer limit, then the next N of the catalogue; no extra library levels in the MVP |
| 12 | Live sky model, first cut | quantised reuse 0.5 deg / 2 % (lever a's values) + keep mask by geometry with a margin of 3 TX beamwidths (`tool.sky.refine_radius_hpbw`) |
| 13 | Face handover | to the face of the smallest scan angle at the transmit instant, hysteresis 2 deg |
| 14 | Re-lattice of a volume tied to another frame | when it has turned by 5 deg relative to the faces since its lattice was laid (else its pointings are turned look by look) |
| 15 | Relief between volumes of different frames | recomputed at a geometry update only for pairs overlapping by more than 1e-4 sr; same-frame pairs from the preparation |
| 16 | Scheduler at an update | revisit phases kept, the dwells in progress completed |
| 17 | Library preparation budget | under 5 min per mission, in the background while the operator edits |
| 18 | Witness instants of RT-7 | 5 per scenario, of which one mid-turn and one after a burn |
| 19 | Manoeuvre test scenario | a copy of TEST_MOON_RV_ATTACK with S01 in the inertial frame, a velocity-frame cap, a 90 deg turn at 10 deg/s and a burn changing the orbit |
| 20 | Refiner (C) | off in the MVP; on only for the volumes RT-7 finds outside +/-10 %, after 30 s of stable geometry |
| 21 | Mission plans | kept as an analysis tool, no longer the Player's default |
| 22 | Version | V6.58.0 at RT-4 (the first played step), raised per step. **Dropped (user, 14 December 2026):** the RT keys sit under `tool.display.rt`, outside the values stamp, and the RF model is unchanged: MODEL_VERSION stays V6.57.1 until the RF model changes |

## 7. Notes for the steps

- The sky "keep" mask of `scanorder.sector_scan` costs 17-20 s on TEST_MOON_RV_ATTACK for nothing blinded (2.2); RT-3 option 3
  would also shorten today's plan swaps, independently of the rest.
- TEST_MOON_RV_ATTACK's REFERENCE set costs 75 min for one plan (2.1): a "same inputs" check (the volumes' masks on the faces and
  the sky within the thresholds) before a mission plan is computed would save that time today, also independently.
- Gap B (online resource manager) and gap C (planning fast enough) of `Radar_skeleton_gap_analysis.md` are the same
  work as RT-2 to RT-6; gap D (live environment) is RT-3.

Status (14 December 2026): both quick wins are coded. Quick win 1 (b2b0719): `scanorder.sector_scan` takes its keep
mask from `optimizer.sector_keep` (the keep share of `sector_sky`, identical, without the full sky rise;
TEST_MOON_RV_ATTACK `scans_of` 17.7-19.6 s -> 0.5-1.8 s). Quick win 2: the "same inputs" check of `sim/mission_plans.py`
(an instant whose planner inputs are those of the last plan computed takes that plan again, marked "reused"),
settings `[tool.display.plan_reuse]` of `radar_system.toml` (`same_inputs`, `geometry_deg`, `radius_pct`,
`closing_mps`, status D).

## 8. RT-1 and RT-2 as built (13 December 2026)

User decision (13 December 2026): the real-time engine must load and play scenarios without precomputed plans, in
real time, as the first brick of the game, with the methods that keep a credible waveform choice, not far from the
reference model. A finding before coding: LIGHT chooses a volume's waveform per 1-deg bin JOINTLY over the bins
(`optimizer._plan_waveforms`: a dynamic programme over the 5-deg groups, at most `max_wf_per_sector` waveforms,
weighted by each bin's positions, an energy / time sweep against the face power), so a library of fixed per-bin
waveforms cannot reproduce it. Hence RT-1 option (a): the library keeps only what is free of the attitude, and the
SAME choice is redone live from it and the live positions. No wiring into the Player / engine yet (RT-3 to RT-6).

### 8.1 What was built

| Piece | Where | What |
|---|---|---|
| Faster joint choice | `optimizer._plan_waveforms` (former code kept as `_plan_waveforms_ref`, run without numba) | segment aggregates by running sums (the same additions in the same order), the alpha sweep and the DP compiled with numba (`_pw_sweep`), one `_Plan` per distinct choice: 0.85 ms per call against 21.5 ms |
| Ranking of a volume's plans | `optimizer.rank_plans`, `_rank_key`, `_short_rank` (module level, the closures of `_best_plan` call them) | the planner's own key, shared with the live allocator |
| Volume library (RT-1) | `radar/rt/library.py`, cache `cache/radar/rt/lib_<key>.pkl` | per volume: LIGHT frequency (the rule's quiet centre), LIGHT catalogue (256 candidates on the test volumes) and its costs, per spacing (1.4, 2.0, 1.3) the cells per position and the fitting candidates, per (candidate, quantised Pfa) the broadside noise / burn-through ranges (`parts_at`, the planner's cache key); the Pfa is quantised to 1/20 decade (`detection.quantise_pfa`), so the ranges are the planner's bit for bit; the levels of 0.25-2 x the build's position count solved at build, the others when met |
| Live choice (RT-1) | `radar/rt/allocate.volume_plan` | per spacing: ranges from the library, `prune_dominated`, `_plan_waveforms` (the same function), the R5 (b) jammer alternative; the spacing by `rank_plans`; result in the `_plan` format plus loads per face; plans and pruning kept per identical inputs |
| Live geometry (RT-2) | `radar/rt/geometry.py`, cache `cache/radar/rt/lattice_*.pkl` | `FaceLattice`: every pointing of the four faces' lattices (all shifts) a volume could count, laid with the planner's arithmetic, with the raster cells of its occupancy square; live, a square wholly in / out of a cap is decided by an angle test (margin 1e-6 deg), the edge squares evaluate their cells with the planner's mask function (`Sphere._mask`, relief included); counts kept per volume place (a ship-frame or whole-sphere volume costs nothing after the first update); `face_split` on a 1-deg raster |

### 8.2 Bit identity of the planner after the refactor

- 93 captured `_plan_waveforms` calls of LIGHT plans (TEST_MOON_VELOCITY_FRAME t = 0, 3332 s: 36; TEST_MOON_RV_MANOEUVRE t = 0, 64,
  120, 230, 270 s: 57; 76-bin plans and surface-column plans of 152, 456 and 684 columns): every output field
  (choice, energy / time / range / scale / PAE per bin, face fractions, short share, objective) equal to the old code's,
  for the new path and for the kept reference.
- The whole LIGHT plan of TEST_MOON_RV_ATTACK at t = 0 recomputed with the new code: equal field by field to the old code's
  (0 differences, 73 s against 77 s; the planner's time is elsewhere).

### 8.3 Fidelity against RULES LIGHT (27 volume-instants)

Instants: TEST_MOON_RV_ATTACK 0 and 254 s (in the 2.7 deg/s turn); TEST_MOON_VELOCITY_FRAME 0 and 3332 s; TEST_MOON_RV_MANOEUVRE 0, 64 (in the
90 deg turn at 10 deg/s), 120, 230 (in the roll turn) and 270 s (after the burn). The sky factor
(T_sys cold / budget)^(1/4) is taken from the LIGHT plan (it is RT-3's); a volume relieved in part is given LIGHT's
relief code (the relief is RT-4's).

| Measure | Result |
|---|---|
| Positions per face and bin vs `positions_table(keep=None)`, 3 spacings | identical in 81 / 81 (bit for bit) |
| Volumes with no body in the main lobe (21) | per-bin waveform identical in 902 / 902 populated bins (100 %), spacing identical, ranges and pulse scales identical, face energy / time fractions identical |
| Volumes with the Moon in the main lobe (6: MANOEUVRE S02 at 64-270 s, TEST_MOON_VELOCITY_FRAME SP and S03 at 0) | 57 / 289 bins (20 %): LIGHT's surface columns (requirement classes in front of the surface, clutter-blinded pointings) change the positions by 1.8-41 % and the ranges; RT-3 |
| All bins | 959 / 1191 (80.5 %) |
| Same, sky factor 1 (cold sky) | 418 / 1191 (35 %): the sky factor is RT-3's first need (TEST_MOON_RV_ATTACK S01: the Moon raises T_sys by 4.1 dB, factor 0.789) |

### 8.4 Timings (main PC, one process)

| Piece | Time |
|---|---|
| `FaceLattice` build, per (frequency, spacing) | 0.19-0.29 s (3 per frequency); 2 ms from disk |
| Library build, per volume | 1.5-12 s (about 10 000 solves; the first volume of a process the slowest), 0.35-0.40 MB, loaded in 10-27 ms |
| Geometry update, per volume, 3 spacings | whole sphere 0.14-0.27 ms; caps 0.6-1.4 ms; caps with a relief 14-27 ms; place unchanged 3-18 us |
| Face split (1 deg) | 1-3.5 ms per rotated cap, 0.1 ms whole sphere (the planner's 14-170 ms) |
| Choice, per volume, 3 spacings | same inputs 0.2-0.5 ms; positions changed at the same Pfa level 1.3-5.8 ms; a new Pfa level (pruning redone) 6-13 ms; a level not yet in the library about 0.1 s more (one solve per candidate) |

For 4 volumes: a turn that moves two caps costs about 2 x (1 + 3) + 2 x 0.3 = 9 ms per update, every volume moving
and changing Pfa level about 45 ms: above the 5 ms mean / 20 ms worst of section 6 #6. Proposals in 8.5.

### 8.5 Open points ([D] proposals)

| # | Point | Proposal [D] |
|---|---|---|
| 23 | Spacings evaluated at each update | the spacing in play only; the three re-ranked at most every 10 s of scenario or at a Pfa level change (cuts the choice to ~1/3) |
| 24 | Surface clutter columns (Moon / Earth in the main lobe) | RT-3: the planner's `_surface_columns` from a per-volume table prepared once (classes, clutter ratio per candidate and surface), the live part only the classes per pointing |
| 25 | Relief between volumes | RT-4 computes it (section 6 #15); the counts already take it (exact, 14-27 ms); a relief kept per volume place |
| 26 | Encumbered spectrum (jammers, exclusions) | the library takes the coarse centre nearest the core middle (LIGHT chooses by geometry there): to frame with RT-3 / RT-8 |
| 27 | Library Pfa span | 0.25-2 x the build's count (`tool.display.rt.library_positions_span`) |
| 28 | Face split raster | 1 deg (`tool.display.rt.split_res_deg`), share error <= 5e-4 |
| 29 | Re-lattice after 5 deg (#14) | not needed for the counts (exact at every update); kept for the scheduler's scan orders (RT-5) |

## 9. RT-3 as built (13 December 2026): live sky and surface clutter

User decision (13 December 2026): go on with RT-3 and the [D] proposals #23-29. Goal: RT-1 + RT-2 + RT-3 need nothing
from a precomputed plan except what RT-4 brings (the relief between volumes, the mission-level allocation). Before the
comparisons, every RULES LIGHT reference was computed again on this branch (`repointing.accel_max_dps2` = 7.9 now
enters the band losses, so the plans made at 15 deg/s2 were not reused).

### 9.1 What was built

| Piece | Where | What |
|---|---|---|
| Planner split (code motion only) | `optimizer._environment` -> `_environment_fixed` (structure, stand-off jammers, blockage, structure mask: volume-free) + `_environment_surfaces` (the surface part, which depends on the volume) | same operations in the same order; the TEST_MOON_RV_ATTACK t = 0 LIGHT plan recomputed with the split is equal field by field to the one made before it (0 differences) |
| Live sky (a) | `radar/rt/livesky.py`: `LiveSky`, `volume_sky`, `factor_of` | for one volume in the ship frame at the present attitude: the planner's `_sky_and_env` result (sky summary and T_sys budget, keep share per raster cell, S surface data), same order of operations. Kept across updates: the **adopted sky** (each body and the galactic frame stay as adopted while they move less than 0.5 deg, the radius changes less than 2 % and the surface closing speed / spread less than 1 m/s; lever a's rule; 0 / 0 = exact), one **rise layer** per adopted body and one for the galaxy (rise per evaluation direction and per sub-point of the refined cells, filled when a volume asks for it), the sky-free environment per evaluation direction, and the result per (volume mask, adopted sky) |
| Positions without blinded cells | `geometry.positions(..., blind=)`, `geometry.blind_cells` | the planner's `positions_table(keep)`: lattice squares that hold a blinded cell are decided cell by cell |
| Fast exact mask | `geometry.mask` | `Sphere.mask` (relief included), the same array: a dot product with a 1e-6 deg margin, then the planner's formula on the edge cells only; whole-sphere volumes share one mask whatever their frame |
| Surface clutter columns (b), [D] #24 | `radar/rt/surface.py`: `columns`, `has_surfaces` | geometry-free part kept per volume in its library: the candidates' range parts at each requirement-class range (`optimizer._range_parts` with the criterion at the class range). Live part: the S surface data from the live sky (classes per evaluation direction, clutter ratios, no-volume cells), then the planner's `_surface_columns` itself; the R5 (b) jammer alternative as in `_freq_ranges`; the result kept per (live sky object, spacing, positions) |
| Chain | `allocate.live_plan` | library -> mask -> live sky -> positions without blinded cells -> columns when the volume sees a surface -> choice (`volume_plan`, which now plans over columns and brings the plan back to bins with `optimizer._plan_to_bins`) |
| [D] #23 (c) | `allocate.LiveChoice` | at each update only the spacing in play is evaluated; all three are ranked again after `tool.display.rt.rerank_period_s` (10 s of scenario time), when the Pfa level of the spacing in play changes, or at the first update |

New settings (status D, 2026-12-13): `tool.display.rt.sky_body_reuse_deg` 0.5, `sky_body_reuse_dist_pct` 2,
`sky_closing_reuse_mps` 1, `rerank_period_s` 10. values_stamp unchanged (de6aaccce073835d). (14 December 2026:
`rerank_period_s` set V, 13.3; the three reuse thresholds still D.)

### 9.2 Equality proofs (the 27 volume-instants of 8.3: nothing from LIGHT except the relief codes)

| Check | Result |
|---|---|
| `volume_sky` vs `optimizer._sky_and_env` at the same instant (exact layers, 0 / 0) | **27 / 27 bit-identical**: summary (every key), keep array, S surface data; the sky factor equals the LIGHT plan's in every volume (0.7886-0.99998) |
| `geometry.mask` vs `Sphere.mask` | 27 / 27 identical |
| Full chain (`live_plan`) vs RULES LIGHT | **27 / 27 volumes identical**: spacing 27 / 27, waveform per bin **1191 / 1191 (100 %)** (RT-2: 80.5 %, 35 % with a cold sky), positions per bin, ranges and pulse scales exactly equal (ratio 0), face energy / time fractions exactly equal, the 6 Moon-in-the-main-lobe volumes included (surface columns) |
| Note | TEST_MOON_VELOCITY_FRAME t = 0 S03: the faces reported in LIGHT's result were moved afterwards by the planner's mission-level face rebalancing (`_moved`, `_faces_planned`); the planned faces are identical to RT's. That rebalancing belongs to RT-4 |

### 9.3 Timings (main PC, one process, one heavy run at a time)

Cold, per volume, at the 27 instants (first call; exact layers):

| Stage | Time |
|---|---|
| Live sky, a volume that needs a new Moon layer (whole sphere or a large cap with the Moon in view) | 8-72 s (the planner's own sky for the same volume: 9-50 s) |
| Live sky, a volume that reuses layers built for another volume | 0.45-5.7 s (planner 6-65 s) |
| Live sky, a volume far from the bodies | 5-70 ms |
| Surface columns (Moon in the main lobe) | 1-2.2 s cold; 0.15 s per spacing warm (`_surface_columns`: clutter gain 30 %, its own loops 30 %, quantiles 12 %, positions by class 7 %) |
| Positions (lattice, without blinded cells) | 0.6-17 ms |
| Choice | 9-13 ms (0.23-0.54 s when a new Pfa level needs the library's solves) |
| Same inputs again (result kept) | 0.5-2.7 ms per volume (surface volumes included, the columns kept) |

Along the scenarios (`LiveChoice`, default reuse values, no relief):

| Scenario | Per update (all volumes) | Why |
|---|---|---|
| TEST_MOON_RV_ATTACK 0-550 s every 5 s (2 volumes) | **median 1.2 ms**, mean 812 ms, p95 2.5 s, worst 20 s (first update: the Moon's layer) | Moon fixed in the ship frame: its layer adopted once; the Sun and the galactic frame are re-adopted every ~20 s, and each time the whole-sphere S01 is reduced again (2.4 s: going over 1.3 M raster cells and 3.5 M sub-points, the weighted quantile, the ADC margin loop) |
| TEST_MOON_VELOCITY_FRAME 0-1800 s every 60 s (4 volumes) | **14-28 s at every update** | the Moon moves 0.5-0.6 deg per minute in the ship frame: a new Moon layer at every update (the planner pays the same) |
| TEST_MOON_RV_MANOEUVRE (90 deg turn at 10 deg/s) | not run along the turn: one new Moon layer per 0.05 s of scenario at 0.5 deg | cold costs of 9.2 apply at every adoption |

Against the budget of section 6 #6 (5 ms mean / 20 ms worst): **met while no sky entry is adopted again** (TEST_MOON_RV_ATTACK
between adoptions: 0.5-1.2 ms for both volumes; the choice with [D] #23 evaluates one spacing). **Not met when a body or
the galactic frame is adopted again**: seconds for a whole-sphere volume, tens of seconds when a large body moves.
Exact equality with LIGHT is kept, so the cost of the exact sky is LIGHT's own sky cost. A real-time sky needs the
open points below.

### 9.4 Open points ([D] proposals)

| # | Point | Proposal [D] |
|---|---|---|
| 30 | Where the live sky runs | in a background thread (RT-6): the allocator reads the last finished `volume_sky` result per volume; a new adoption starts the recomputation and the previous result is used until it ends. The age of the sky used is shown in the Player |
| 31 | A large body that moves (TEST_MOON_VELOCITY_FRAME, MANOEUVRE turns) | RT-3b: the coarse rise map per face (3.5 option 2: the body disk convolved with the azimuthal-mean pattern, FFT per face and band), measured against the exact layers (target: the 0.5 dB of C1); the exact layers stay the reference and the refiner |
| 32 | Reduction of a whole-sphere volume (1-3 s with every layer kept) | aggregate the raster cells per evaluation direction (their T_sys is shared) before the weighted quantile, cache the ADC margin per surface state; equality with LIGHT to be measured rather than proven (sort order of the weighted sums) |
| 33 | Surface columns warm (0.15 s per spacing) | split `_surface_columns` into a part prepared per volume and surface state (Doppler residual, clutter limits per class) and a live part (blinded pointings, quantiles, gains), with the same bit-identity proof as here; columns redone only on a change of the adopted sky |
| 34 | Reuse thresholds | 0.5 deg / 2 % / 1 m/s (lever a's), to measure against the exact sky along TEST_MOON_RV_MANOEUVRE once #30-31 exist |
| 35 | Memory | one layer is 52 MB (4 x 1.6 M evaluation keys, float64) plus its sub-points; at most ~3 layers per frequency today: keep, or store only the keys asked for (sparse) if a mission uses several frequencies |

## 10. RT-4 as built (13 December 2026): live allocator, background sky, coarse rise map

User decision (13 December 2026): RT-4 with [D] #30 and #31. Goal unchanged: play a scenario with no precomputed plan
in real time, the waveform choice credible and close to the reference planner. The RULES LIGHT references of RT-3
(section 9) were kept: the values stamp moved since (TM-1, range ambiguity: d528d0e400635b66), but the keys it added
are all `tool.loop` keys of the play (`radar/loop/outcome.py`, `radar/loop/track.py`), none read by the planner, and
the planner's code changed only in comments since RT-3 (`git diff d3c0950 HEAD`): the LIGHT plans are unchanged.

### 10.1 What was built

| Piece | Where | What |
|---|---|---|
| Live allocator (RT-4) | `radar/rt/mission.LiveMission.update(mission at t)` | the LIGHT chain at mission level with the planner's own functions: (1) every volume's live plan (`allocate.live_plan`, its relief left out); (2) the **relief** between volumes computed live (`redundancy.relief` on the live plans, each volume judged at its request: a LIGHT plan re-plans no degraded volume, so its confirmation cuts none); a relieved volume planned again with its relief code, relieved in full: RELIEVED (no face, its own plan kept, as `optimizer._run`); (3) per volume its faces (`optimise_sector`'s figures, `mission.faces_of`) and its face overlap (`optimizer.face_overlap`); (4) the allocation rule (`allocation.allocate_rule`, `solve_greedy` as in LIGHT), the **mission-level face rebalancing** (`allocation.moved_results`) and the rule again on the moved totals (`optimizer._assemble_moved`) |
| Inputs from the play | `update(..., tracking=, compute=)` | the confirmation / track loads and the always-on processing in the planner's result sections; none: the search and the radar model's always-on only. The relief and the moves do not depend on them (each share at its least cost; each volume judged at its request); the levels, statuses and revisits held do. `tracking.budget` is never called (68-85 s cold on these missions: the Ku sizing; tracks are real tasks in the play) |
| Reuse between updates | `LiveMission` | the relief and each face overlap kept per identical inputs, and kept while every volume turned less than `tool.display.rt.relief_reuse_deg` (0.5 deg) on the faces since they were computed and plans the same waveforms (spacing, choice per bin, Pfa level) with ranges within `relief_reuse_range_pct` (1 %); 0 / 0: computed at every change (exact) |
| Background sky ([D] #30) | `radar/rt/livesky.BackgroundSky` | `get()` answers at once with the last finished `volume_sky` result of the volume and its age (scenario seconds since the instant it was computed for); when the present inputs differ (mask, environment values, adopted sky), one worker thread computes the newest inputs of that volume (one job per volume at a time); the first result is waited for. `live_plan` / `LiveChoice` / `LiveMission` take it: live positions without the cells that result blinds, a surface volume's columns on the mask its surface data belong to; `sky_age_s` per volume and for the mission (`update()["sky_age_s"]`, for the Player later; no UI file touched). The adoption has its own lock, so the main thread is never blocked by a running volume; the numba sums of `radar/rf/sky.py` are `nogil` (same results) |
| Coarse rise map ([D] #31, RT-3b) | `livesky.coarse_rise_map`, `LiveSky(coarse=True)` | `body_rise_k` is the convolution, in the face's (u, v), of the body's disk by the azimuthal-mean RX pattern g (w dOmega = du dv): the disk's covered share per pixel (4 x 4 points) on a grid of `tool.display.rt.sky_coarse_step_lam_d` (0.25 lambda / D_env: 309 x 309 over [-1, 1] at S), g sampled at the pixel offsets with its near part (rho <= R_MAX) and its far part each scaled to their exact integrals, one FFT product (size 618, no wrap); the rise at any direction by bilinear interpolation. Used for the bodies of at least `tool.display.rt.sky_coarse_body_deg` (5 deg: the Moon or a planet from orbit, never the Sun); the rest of the live sky unchanged (layers, refinement, reduction) |
| Library key | `library._stamp` | the parameter stamp hashed once per loaded parameter set (it cost 1.7 ms per volume per update) |

New settings (status D, 2026-12-13, all `tool.display.rt`, outside the values stamp): `relief_reuse_deg` 0.5,
`relief_reuse_range_pct` 1, `sky_coarse_body_deg` 5, `sky_coarse_step_lam_d` 0.25. values_stamp unchanged
(d528d0e400635b66). (14 December 2026: `sky_coarse_body_deg` and `sky_coarse_step_lam_d` set V, 13.3; the relief
reuse pair still D.)

Later changes to the background sky (14 December 2026): the age is no longer the time since the result's inputs
instant but the time since the result stopped being the present one (RT-6, [D] #52, 12.2 point 4); a stale result
older than `sky_age_slow_s` is waited for (RT-6, #30); a result is kept as the present one while the volume turned
less than `sky_turn_reuse_deg` (RT-6b, #60); the slot is per (volume id, band, frequency, relieved or not), no longer
per (volume id, band, frequency) (RT-6b, 13.2 point 9). The played model builds its live sky with the coarse map on
(`LiveSky(coarse=True)` in `radar/rt/play.LiveComputer`).

### 10.2 Equality with RULES LIGHT (the 27 volume-instants of 8.3, nothing from LIGHT)

`LiveMission.update` on the mission at each instant (exact sky layers, relief reuse 0 / 0), against the LIGHT result:

| Check | Exact live sky | Coarse rise map (#31) |
|---|---|---|
| Relief (16 relieved entries over the 9 instants: code, share, coverers) | **identical 9 / 9 instants** | identical 9 / 9 |
| Statuses (OK / RELIEVED; 8 RELIEVED) | 27 / 27 | 27 / 27 |
| Spacing, waveform per bin | 27 / 27, **1191 / 1191 bins** | 27 / 27, **1191 / 1191 bins** |
| Positions, ranges, pulse scales, Pfa, short flags per bin | exactly equal | within 7.8e-5 relative |
| Sky T_sys budget | exactly equal | within 2.1e-4 dB |
| Face overlap (every pair k>j, every figure) | exactly equal | within 7.8e-5 relative |
| Faces after the moves (every figure), planned faces of a moved volume | exactly equal | within 4.9e-5 relative |
| Mission-level face rebalancing | TEST_MOON_VELOCITY_FRAME t = 0: S03 moved, the same energy per face (0.00026 -> 0.00059 on F1, 0.00044 -> 0.00007 on F4 ...); no move elsewhere, as LIGHT | the same move |
| Allocation rule (LIGHT's tracking / compute sections given as the play's loads) | same demands, levels and split per face exactly equal | levels equal, split within 4.9e-5 |
| Moves with no tracking input | the same moves | the same moves |

### 10.3 Timings (main PC, one process, one heavy run at a time)

One update per instant, cold process per scenario (first update of an instant, exact sky):

| Scenario (instants) | RT-4 cold | of which relief | relieved volumes again | allocation | LIGHT (same instant) | Same inputs again |
|---|---|---|---|---|---|---|
| TEST_MOON_RV_ATTACK (0, 254 s) | 18.0-20.8 s | 0.23-0.24 s | 0.23-0.64 s | 1 ms | 45-121 s | 12 ms |
| TEST_MOON_VELOCITY_FRAME (0, 3332 s) | 10.1-31.3 s | 0.6-0.8 s | 2.1-2.4 s | 2-4 ms | 44-144 s | 11-215 ms |
| TEST_MOON_RV_MANOEUVRE (0-270 s) | 21.9-49.1 s | 0.36-0.64 s | 0.3-2.2 s | 1 ms | 143-286 s | 3.6-30 ms |
| Same, coarse map | 4.1-15.6 s (RV 4.1-7.4, VELOCITY 4.2-15.6, MANOEUVRE 7.4-15.3) | | | | | |

The same inputs again cost 3.6-215 ms (215 ms: a surface volume's columns), of which ~6-10 ms for the mission's copy and frame resolution and ~2 ms for the
rule; a small mission of two ship-frame caps costs 1.8 ms. The relief costs 0.2-0.8 s whenever it is computed.

Along the scenarios (`LiveChoice` [D] #23, default sky reuse 0.5 deg / 2 %; the pace of an update = its scenario step /
the speed, the rest slept; time on the critical path = the main thread's update):

| Run | Critical path after the first update (median / p95 / worst) | Sky age (scenario s) | Notes |
|---|---|---|---|
| TEST_MOON_VELOCITY_FRAME 0-600 s every 60 s, exact sky in the foreground | 25.0 s / 31.4 s / 33.9 s | 0 | the Moon (0.5-0.6 deg per minute) adopted again at every update, a new layer and the whole-sphere reduction each time; relief computed every update (0.6 s: the ranges move > 1 %) |
| same, coarse map in the foreground (0-1800 s) | 5.5 s / 9.2 s / 9.5 s | 0 | sky 4.4-4.8 s per update (now the reduction of the whole-sphere SP, [D] #32), surface columns 2.4 s (#33) |
| same, exact sky in the background, x100 (0.6 s per update) | 0.16 s / 1.5 s / 2.6 s | up to 600 (mean 300) | the worker cannot follow x100: 14-28 s of sky per minute of scenario |
| same, coarse map in the background, x100 (0-1800 s) | 0.12 s / 4.6 s / 5.3 s | 60-660 (mean 323) | the worker still behind at x100 (4-9 s per minute of scenario, #32-33); the p95 are relief re-computations and the worker's numpy work sharing the interpreter |
| TEST_MOON_RV_MANOEUVRE 50-80 s every 1 s, coarse map in the background, x100 (0.01 s per update) | 39 ms / 1.4 s / 4.2 s | up to 19 (mean 8) | outside the turn 25-55 ms; in the 90 deg turn at 10 deg/s 0.8-1.8 s per update: the relief is computed again at every update (the volumes turn 10 deg between updates, beyond the 0.5 deg reuse: 0.47-0.67 s) plus the face overlap of the turning volumes (0.3 s); one update 4.2 s (a RELIEVED volume's own plan, its surface columns on a fresh sky result) |

Against section 6 #6 (5 ms mean / 20 ms worst per update without the sky): met for a stable geometry (1.8-12 ms with the
copy of the mission) but not during a turn (the relief and the face overlap, 0.5-1 s) nor at x100 with a moving large
body (the sky, even coarse, stays seconds per adoption: #32-33). The background sky keeps the sky out of the critical
path; the age it reports is the price: at x1-x10 the coarse sky (4-9 s per minute of scenario on
TEST_MOON_VELOCITY_FRAME) keeps up, at x100 it does not.

### 10.4 Coarse rise map against `body_rise_k` (per direction)

The Moon of the 9 instants (radius 26.6-44 deg), 4 faces each, at the raster cells of the face's scan zone (every 37th
cell and every cell within 3 HPBW of the limb, 8 000-69 000 directions per face), error on T_sys (cold T_sys + rise):

| Grid step (lambda / D_env) | Max | p99 (worst face) | Mean | Map per face |
|---|---|---|---|---|
| 0.5 | 0.36 dB | 0.26 dB | 0.019 dB | 6 ms |
| **0.25** | **0.14 dB** | **0.075 dB** | **0.005 dB** | **15 ms** |
| 0.125 | 0.10 dB | 0.029 dB | 0.002 dB | 78 ms |

The errors sit at the limb (away from it: 0.03 dB at most); the volumes' T_sys budget (a position quantile) moves by
2e-4 dB at most (10.2). The exact rise at a raster cell is cheap (numba: 0.04-0.3 s per face); the live sky's cost was
the 64 sub-points of every refined cell near a large body's limb (millions of near-zone sums), which the map serves by
interpolation.

### 10.5 Open points ([D] proposals)

User, 13 December 2026: #30, #31, #36 and #38 validated as proposed; #37 option c: the relief of pairs of volumes in one frame computed in that frame (unchanged in a turn), the other pairs in the background like the sky (last finished relief kept, its age reported).

| # | Point | Proposal [D] |
|---|---|---|
| 30 | Background sky | done as proposed (10.1); the Player shows `sky_age_s` (RT-6). Proposal: a sky older than 30 s of scenario flagged in the Player (an amber age), and the pace slowed (RT-6 rule of "the pace slows rather than the fidelity drops") when the age exceeds 60 s |
| 31 | Coarse rise map | thresholds: on by default for bodies >= 5 deg at 0.25 lambda / D_env (T_sys within 0.14 dB per direction, 0.5 dB target of C1; 100 % of the bins identical on the 27 volume-instants); acceptance rule kept for later scenarios: waveform bins identical >= 99 % and T_sys budget within 0.1 dB against the exact layers on the witness instants of RT-7, else the exact layers for that body. The exact layers stay the reference and the refiner |
| 36 | Margin reuse PRIO_SEARCH (part of RT-4 as framed) | **not done**: LIGHT's reuse is bound by the revisit floor `rr_min_s` on TEST_MOON_RV_ATTACK / MANOEUVRE (g = 2 and 10) and by the compute budget on TEST_MOON_VELOCITY_FRAME (memory bandwidth: g = 1.55 at t = 0; S beams: g = 17.95 at 3332 s), found through full re-assemblies (tracking, compute, scheduler budgets: 70-85 s cold for the tracking budget alone). Proposal: in the play, the margin is taken from the live load meter (`radar/loop/live_load.py`, measured beams / memory bandwidth / time) by the rule's spare step (`solve_greedy`, h_max), framed with RT-5 |
| 37 | The relief during a turn (0.5-0.7 s per update, plus the face overlap 0.3 s) | in the background like the sky (the last finished relief kept while the volumes turn, its age reported), or computed in the volumes' own frames for pairs of the same frame (their relief does not change in a turn: TEST_MOON_RV_MANOEUVRE S01 / S03 are inertial / velocity, S02 ship) |
| 38 | Copy and resolution of the mission (6-10 ms per update) | the simulator gives the mission at t without the deep copy; the frames resolved once per volume per update (RT-6) |
| 32-33 | Whole-sphere reduction (4.4 s per adoption with the coarse map on TEST_MOON_VELOCITY_FRAME's SP), surface columns (2.4 s) | now the live sky's cost once #31 is on: as proposed in 9.4 |

The face overlap cache is keyed by the plan's content (`_digest`), not by the plan object (a surface volume's plan is a new
object at every call); the 27-instant equality runs above predate that keying change (same values, the cache only).

## 11. RT-5 framing (13 December 2026): engine hot update

Row RT-5 of section 5, with the user's decisions #36, #37 (option c) and #38 of 10.5. Framed before coding; every new
value below is a [D] proposal with its reasoning. Not in RT-5 (RT-6): the Player's triggers and rate cap, the sky /
relief age display, the live model as the Player's default. No ui/ file is touched.

### 11.1 Purpose, inputs, outputs

| | |
|---|---|
| Purpose | When the live allocator (radar/rt/mission.LiveMission) gives a new plan, the RUNNING fast engine takes it in place, with no restart: the scheduler's dwell sources replaced in place (revisit phases kept), the look tables from the volumes' kept rows (the library's), the per-look face handover (gap A3: a look turned beyond its face's scan limit goes to the face that sees it instead of being lost). Played = headless kept: the update is a function of the engine's state at the instant it is applied, the same in both modes |
| Inputs | LiveMission.update(mission at t) (its sectors with `_rt`, relief, power allocation, the resolved mission), the engine (radar/loop/fastengine.FastEngine and its FastScheduler, Pointer, ConfirmManager), the live load of the steps played (#36) |
| Outputs | `FastEngine.hot_update(plan)` (the engine changed in place, a report: sources kept / changed / added / idled, pointings added, rows built, wall time per stage); `FastScheduler.adopt(new, t)`; `radar/rt/play.py`: the live plan in the engine's format (`engine_plan`), the margin reuse from the live load (`ReuseMeter`, #36) and a minimal driver (`HotPlans.update(engine, t)`, the triggers being RT-6's); `RadarPlayer.hot_update(plan)`; the handovers counted per face in the steps (`FastStep.handed`) |

### 11.2 Design

1. **Live plan in the engine's format** (`play.engine_plan`): per volume OK the planner's result keys the engine reads,
   built from the live plan (`_rt`): `_plan`, `faces`, `rr_target_s`, `frequency`, `beam_spacing_hpbw`,
   `scan_tx_by_bin` (TX time and positions per dwell per 1-deg bin, optimise_sector's formula), `wf` / `wf_set` /
   `wf_by_bin` (optimizer._wf_dict, the 5-deg groups as optimise_sector builds them: the live load's cost model and the
   faces' heat read them); the relief and the power allocation of the update; `margin_reuse` from #36. The sections a
   live update does not compute (the tracking budget: confirmation specifications, Ku track levels, face contiguous
   limits and calibration loads; the scheduler's harmonic faces) are CARRIED from the plan the engine plays ([D] #44).
2. **Scheduler adopted in place** (`FastScheduler.adopt`): a new FastScheduler is flattened from the new plan (its
   sources, frames, pointings), then merged into the running one. Lanes (4 faces x 2 bands) are the same; per lane the
   sources are matched by (kind, label): a matched source keeps its state (next release, frame counter, its Poisson
   generator), takes the new period, priority, service and frames; an unmatched new source is added (its first release
   within one dwell step after t, its own draw); an old source no longer planned is idled (no release). The released
   tasks in the queues, the slots, the pauses, the faces' heat and shedding, the injected confirmation stages are kept
   as they are. Search frames identical to those in play are reused (same indices): an update that changes nothing
   leaves the scheduler bit-identical.
3. **Revisit phase** ([D] #41, revised by the user on 14 December 2026): a matched source's wait to its next release
   is scaled to its new period (next = t + (next - t) x P_new / P_old: a faster revisit acts at once, a slower one
   postpones; formerly the release instant was kept, so a speed-up waited up to one former period); a search source
   whose frames changed keeps its lattice shift counter; its dwell index goes to the same fraction of the new frame (idx_new = floor(idx_old x n_new /
   n_old)). Reason: the bit-reversed Morton order is prefix-uniform, so the fraction of a frame done is the fraction
   of the volume's directions visited this revisit, whatever the lattice; the next dwell then comes on time.
4. **Pointing table append-only** ([D] #43): the pointings of new frames are appended (the dwells already released and
   the looks transmitted keep valid indices, the Player's beams too); a restart (seek) builds a new engine, which
   compacts. Growth is bounded by the re-lattice rule (#39) and the reuse of identical frames.
5. **In-flight work** ([D] #42, #16 of section 6): the dwells released before the update and the looks transmitted but
   not yet judged complete on their own pointings and are judged with the new look tables (the update report counts
   them); the confirmations and tracks in progress go on (they are the radar's).
6. **Scans** (the lattice per volume and face, `scanorder.sector_scan`): rebuilt only for a volume whose scan inputs
   changed (spacing, frequency, TX time per bin, faces, relief code, blinded cells) or, for a volume not tied to the
   ship, when it has turned by `relattice_deg` on the faces since its scan was laid ([D] #39, = #14 confirmed);
   between re-lattices its pointings are turned look by look (gap A1, exact) from the attitude they were laid at (the
   Pointer keeps each pointing's direction in its volume's frame). The blinded cells come from the live sky's keep
   (the volume's `volume_sky` result, bit-identical to `optimizer.sector_keep`, 9.2), not computed again.
7. **Look tables from the library** (`tables.sector_table(..., rows=)`): the rows (`montecarlo.bin_model`) are kept
   per volume in its library, keyed by (bin, waveform, Pfa, spacing, reach, short flag, eclipse share): a new table
   costs only its new rows. The eclipse share of a live plan is 0 (no global optimiser history; 3.1 risk 3).
8. **Face handover per look** ([D] #40, gap A3): a look turned beyond the scan limit of its face (band, frequency) is
   transmitted by the face of the smallest scan angle at its transmit instant if that face's scan limit holds it,
   else lost as before. Its time stays booked in its dwell's slot on the source face's timeline (the scheduler is not
   asked again inside a round); its waveform stays the planned one (A2), its SNR at its scan angle on the receiving
   face, its beam width hpbw0 / cos(theta) there. The receiving face's own load is not checked (that is gap B, the
   online resource manager): the handovers are counted per receiving face (`FastStep.handed`) so the error is seen.
   The hysteresis of #13 is not needed per look: a look stays on its face up to that face's scan limit, which is the
   hysteresis (about 30 deg past the faces' 45-deg boundary).
9. **Margin reuse PRIO_SEARCH from the live load** ([D] #45, user #36): `play.ReuseMeter` keeps the executed events
   of the last `reuse_window_s` (scenario time, by event instant: independent of the step sizes, played = headless)
   and measures per face the S time, Ku time, processing load and memory bandwidth (radar/loop/live_load.py's cost
   model) and the S / Ku RX beams (open listening windows x beams per look), with the search part per volume. At an
   update, the rule's spare step (allocation.solve_greedy's spare fill, margin R3): one common factor for the search
   volumes, raised together until a face's measured resource reaches the mission's load ceiling (the volumes on that
   face stop) or a volume its revisit floor (h_max = RR asked / rr_min); each resource's search part scales as g /
   g_played (R1: the plan kept, RR / g). g is quantised down to `reuse_grid_per_octave` steps per octave and changed
   only when the quantised value differs (the look tables and false alarms of a new g are rows to build). The first
   update (no measure) plays g = 1.
10. **Relief (#37 option c)** ([D] #46): every relief raster is kept in its relieved volume's own frame and brought to
    the ship frame of the update by that volume's rotation (identity when the volume has not turned: bit for bit).
    Pairs of volumes of the same frame: computed when their inputs change (requirements, plans as `_same_plan`),
    never because of a turn. A mission where volumes of different frames overlap (all three test scenarios: a whole
    sphere in one frame and caps in another): the whole relief is computed in a background thread like the sky
    (`BackgroundRelief`): the last finished relief is used, its age (`relief_age_s`) reported; the first is waited for.
11. **Mission copy and frames (#38)** ([D] #47): `LiveMission.update(..., copy=False)` takes the simulator's mission
    without a deep copy (shallow copies of the global section and of each sector; nothing nested is changed);
    `truth/engine.mission_at(..., deep=False)` gives the mission at t the same way; the resolved mission of the update
    (frames, spectrum, relief codes) is handed to the engine, which no longer resolves it again
    (`scheduler.mission_for_replay`).

### 11.3 Values ([D] proposals; all `tool.display.rt`, outside the values stamp)

| # | Variable | Proposal [D] | Reason |
|---|---|---|---|
| 39 | `relattice_deg` | 5 deg | #14 of section 6; 5 deg is about 1/12 of the scan limit, the turned lattice keeps its spacing (the look-by-look rotation is exact) |
| 40 | `handover` | on | gap A3: a look beyond its face's limit is seen by the next face; off gives the former "lost by rotation" (comparison) |
| 41 | Revisit phase | wait to the next release scaled to the new period (user, 14 Dec 2026; formerly kept), lattice shift kept, dwell index at the same fraction of the new frame | 11.2 point 3 |
| 42 | In-flight work | completed on its pointings, judged with the new tables, counted | the dwells are ms long, the listening windows < 0.1 s |
| 43 | Pointing table | append-only, compacted at a restart; a dwell whose pointings are already in the table (same directions, face, frequency, beam width, bin, volume, waveform) reuses them (added while coding, see 11.4) | the indices held by the queues, the pending looks and the Player stay valid; without the reuse the table grew by a whole scan at each re-laid lattice (TEST_MOON_VELOCITY_FRAME: 26 k -> 158 k pointings in 20 s) |
| 44 | Tracking section of a live plan | carried from the plan in play; the false alarms per pointing from the live plan (per bin: independent cells x Pfa, the tracking budget's formula) | the tracking budget is 68-85 s (10.1); the confirmation specifications depend on the volume's requirement, not on the attitude |
| 45 | `reuse_window_s`, `reuse_grid_per_octave` | 10 s, 4 | 10 s: several revisits of the slowest test volumes (2-10 s) so the measure is the mean load; 4 per octave: g within 19 % below the spare, few table rebuilds |
| 46 | Relief (#37 c) | same-frame pairs in their frame, kept through turns; cross-frame overlap: background thread, last finished, age reported | user's option c |
| 47 | Mission copy (#38) | shallow copies, resolved once per update | user's #38 |

### 11.4 As built (13 December 2026)

- `radar/loop/fastsched.FastScheduler.adopt(new, t)`: the sources merged lane by lane by (kind, label); frames compared
  (`_frames_equal`) and reused when identical; a changed frame's dwells appended, each dwell's pointings reused when
  their content is already in the table (`_dwell_key`, `_dwell_index`); Poisson draws rescaled; released tasks, slots,
  pauses, heat and injected stages kept (their source indices remapped); `live_pointings()` = the pointings of the
  frames played now. Per pointing its owner face / source (`p_face`, `p_src`).
- `radar/loop/fastengine.FastEngine.hot_update(plan, mission_resolved, rows_of, handover)`: applied at the instant
  the scheduler is final up to (`k_c q`); the per-pointing arrays rebuilt by `_derive` (the former `__init__` loops,
  vectorised, bit for bit: E0), the relief weights normalised over the live pointings; the Pointer rebuilt with the
  new volumes (the old ones kept for the work in flight), each pointing laid at an earlier attitude keeping its
  direction in its volume's frame (`p_dvol`, `Pointer.turn(..., d_vol)`); the confirmation specifications and the
  track settings of the new plan (`ConfirmManager.set_plan`; a volume no longer planned keeps its specification for
  the confirmations in progress); the look tables built with the volume library's kept rows
  (`tables.sector_table(..., rows=)`). Handover (`Pointer.hand_over`, [D] #40) in `_emit` when `handover` is on (off
  for an engine not hot-updated: the former behaviour), counted per receiving face in `FastStep.handed`.
- `radar/loop/outcome.false_alarms_per_pointing`: a live plan's own per-(volume, face) values (`_fa_per_pointing`).
- `radar/rt/play.py`: `engine_plan` (the planner's result keys of a live plan: `wf`, `wf_set`, `wf_by_bin`,
  `scan_tx_by_bin`, as optimise_sector builds them; the tracking / scheduler / compute sections carried, [D] #44; the
  false alarms per pointing, `fa_per_pointing`); `ScanKeeper` ([D] #39: per volume the last scan kept while its
  inputs hold, re-laid beyond `relattice_deg` of turn; the live sky's keep share handed to `scanorder.sector_scan(...,
  keep=, m=)`, no `sector_keep` again); `ReuseMeter` ([D] #45, #36: the events kept with the g each was played with,
  so the search part per volume is per unit of g -- without that the measure mixed two g's and g oscillated between
  1.2 and 2.8 on TEST_MOON_VELOCITY_FRAME; with it g rose 1.41 -> 1.68 -> 2.0 and held); `HotPlans` (the driver:
  LiveMission with the frame relief, ScanKeeper, ReuseMeter, `update(engine)`); `rows_of`. (Since RT-6b the
  LiveMission, the ScanKeeper and the computation are held by `play.LiveComputer`, run by `HotPlans` in a worker;
  `HotPlans` keeps the ReuseMeter and `request` / `ready` / `commit`, `update` = both at once: 13.4.)
- `radar/rt/mission.LiveMission(..., frame_relief=True)` ([D] #46): the relief in the relieved volumes' frames
  (`turn_code`), recomputed when its inputs change (volumes, requirements, frames' names, plans as `_same_plan`; the
  sky through the plans), never for a turn; at once when every pair of the last relief is of one frame, else in
  `BackgroundRelief` (last finished kept, `relief_age_s`). Off by default (RT-4's rule unchanged).
  `update(..., copy=False)` and `truth/engine.mission_at(..., deep=False)` ([D] #47); the resolved mission returned
  (`_mission`) and handed to the engine; the volume library, mask and keep share kept in the live plan (`_lib`,
  `_mask`, `_keep`).
- `radar/loop/player.RadarPlayer.hot_update(plan, ...)`: the looks shown kept, the revisit memory measured again.
- Correction of the framing (point 10): on the three test scenarios the relief pairs are of ONE frame (TEST_MOON_
  VELOCITY_FRAME: S02 by S01, S03 by S01 and S02, all `velocity`; the RV scenarios plan one volume in the first
  20 s): the background path is not exercised by them (named test only).

### 11.5 Measurements (scratch scripts, one run at a time; 13 December 2026)

Equality (bit for bit: looks, look ids, directions, detections, confirmations, lost, handed):

| Check | TEST_MOON_RV_MANOEUVRE | TEST_MOON_RV_ATTACK | TEST_MOON_VELOCITY_FRAME |
|---|---|---|---|
| E0: the engine without update, HEAD vs RT-5 (steps 0.7 / 1.3 / 2 s; per-pointing arrays) | identical | (same plan as MANOEUVRE) | identical |
| E1: hot update with the plan in play at 1.5 s, 4 s after | identical (12 290 looks, 62 det.) | identical (12 290, 47) | identical (1 792, 10) |
| E2: live plan adopted at 2 s by two engines (steps 0.37 / 0.91 / 0.72 vs 2), 5 s after | identical (6 152 looks) | identical (6 152) | identical (1 166) |
| E3: hot engine vs restart on the same live plan: per live pointing p_valid, p_fa, p_rmax, p_rtt, p_w, p_cos0, p_guard; look tables; sources' periods | equal (9 244 pointings, 3 sources) | equal (9 244, 3) | equal (25 984, 6) |

(The oracle draws are stateful: each engine of a pair has its own; with a shared oracle the detections differ.)

Timings (wall, main PC). First update with a changed plan: restart (swap_engine) 0.42 / 0.34 / 0.80-0.90 s, hot
update 0.39 / 0.31 / 0.58-0.88 s (the look tables 0.22-0.37 s of it). Steady updates every 2 s over 20-30 s:

| | MANOEUVRE / RV (1 volume) | VELOCITY_FRAME (4 volumes, surfaces) |
|---|---|---|
| hot update total | 0.07-0.13 s (0.25 once) | 0.26-1.40 s |
| of which look tables (rows kept) | 0-0.04 s | 0-1.0 s (new rows when g or a plan changes) |
| flatten (new FastScheduler) | 0.06-0.10 s | 0.16-0.32 s |
| adopt | 2-9 ms | 3-120 ms |
| derive | 11-23 ms | 23-89 ms |
| LiveMission.update (RT-4's, for comparison) | 5-50 ms (0.3-0.5 s at 20 s) | 0.14-6.4 s |
| pointings in the table | 18 488 (one live plan added once) | 25 984 throughout (dwells reused) |
| scans | laid once, kept turned 9 times | laid 31, kept 29 (inputs changed) |

Handover (MANOEUVRE / RV, per 2 s): lost by rotation [0 5 10 5] per face, handed [0 1 1 0]: the other looks
have no face whose scan limit holds them at their instant (genuinely lost). VELOCITY_FRAME: none lost.

False alarms per pointing at t = 0, the live formula (per bin) on the RULES LIGHT plan vs its tracking budget:
MANOEUVRE 3.13e-3 vs 8.87e-3, RV 3.13e-3 vs 6.00e-3, VELOCITY_FRAME S01 4.22e-2 vs 4.14e-2, S02 2.67e-2 vs 2.48e-2,
S03 4.39e-2 vs 2.95e-2 / 3.71e-2. The budget takes for each 5-deg group the Pfa of the first bin of its waveform
(`wf_set`'s "pfa"); the plan's Pfa per bin varies inside a group (MANOEUVRE: 1.78e-10 and 3.16e-9) and the look tables'
thresholds use the per-bin value: the live formula follows the tables.

### 11.6 Open points

User, 13 December 2026: [D] #39-#47 validated (the four keys status V); the engine draws the false alarms per bin of the live plan (point 1: the per-bin Pfa, more faithful than the budget's first-bin value); the other recommendations accepted.

1. The false alarms of a live plan (per bin) and those of the tracking budget differ by up to x2.8 (11.5): which
   one the engine should draw is the user's (the per-bin value follows the thresholds played).
2. The tracking section is carried from the plan in play ([D] #44): a volume the live plan adds has no confirmation
   until a plan with its tracking budget is played (RT-6 or later: a live tracking budget).
3. The flatten of the new plan (a FastScheduler built at each update, 0.06-0.3 s) could be skipped when the live plan
   is unchanged; not done (no measurement needed it yet).
4. `FastScheduler.revisit_keys` after an update: the idled sources' frames and the reused dwells are counted with the
   live ones; the Player's revisit memory is measured again from the update (RadarPlayer.hot_update).
5. The background relief (cross-frame pairs) is exercised by its named test only (no test scenario has such pairs).
6. The live allocator's own time on TEST_MOON_VELOCITY_FRAME (0.14-6.4 s per update, the sky and surfaces of RT-3 /
   RT-4) dominates the hot update; the rate of the updates is RT-6's.

## 12. RT-6 framing (13 December 2026): triggers and rate cap in the play, the real-time model as the Player's default

Row RT-6 of section 5, with the user's decisions #30 (validated: the sky's age shown, amber beyond 30 s of scenario,
the pace slowed beyond 60 s), #39-#47 (11.6) and the false alarms per bin of the live plan (11.6 point 1). Framed
before coding; every new value is a [D] proposal with its reasoning (12.3).

### 12.1 Purpose, inputs, outputs

| | |
|---|---|
| Purpose | The real-time model (RT-1 to RT-5: LiveMission -> engine_plan -> FastEngine.hot_update) PLAYS in the Player: the live plan is computed again when a trigger of section 3.4 fires, at most at a capped rate, and adopted by the running engine in place. It becomes the Player's default model; the mission plans (when current) and RULES LIGHT online stay available as choices. The Player says which model plays and the age of the sky it plays with (amber beyond 30 s); the play's pace slows when that age passes 60 s. The engine draws the false alarms per bin of the live plan. A headless run plays the same model by the same code |
| Inputs | the radar's own navigation (`RadarInputs.nav`: the ship's attitude, its orbit, hence the volumes' frames), the bodies' surfaces in the ship frame (`RadarInputs.surfaces_at`), the own ship's commanded change instants (attitude commands, impulses, burn start / end: the ship knows its own commands, at their instant only), the mission at t (`truth/engine.mission_at`, deep=False), the play's executed events (ReuseMeter), the speed asked (rate cap) |
| Outputs | `radar/loop/replan.RealTimePlans` (the real-time "planner": triggers, rate cap, the update, its log; the same calls as `PrecomputedPlans` / `BackgroundReplanner`: `poll`, `reset`, `close`, `on`, `log`, plus `next_check`, `check`, `take`); `RadarPlayer.set_planner` (the engine advanced up to each check instant exactly, the check done there); `sim/radar_run.prepare(..., model=)` and `--model realtime --speed X` headless; the Player's Tools > Radar model choice and its state line; `play.engine_plan` with the false alarms per bin (`_fa_by_bin`); the scheduler left as it is when the live plan did not change; the tracking entry of a volume the live plan adds |

### 12.2 Design

1. **The check grid (played = headless).** The triggers are evaluated only at check instants of scenario time:
   `t_k = k x step` with `step = max(check_step_s, speed / rate_cap_per_s)` (12.3 #49, #5), plus the own ship's change
   instants. The engine is advanced EXACTLY to the next check instant (RadarPlayer.advance_to splits its step there;
   the headless loop runs `run_to(next_check)`), then `check(t_k)` decides and, when due, computes the live plan and
   hot-updates the engine there. The update is thus applied at an instant of scenario time that does not depend on the
   wall clock nor on the play steps (the engine's draws are step-independent, RT-5 E2), the same in the Player and
   headless at the same speed. The rate cap is counted in scenario time from the speed asked (`speed / rate_cap_per_s`
   between two updates), so x100 and 20 updates per wall second give one update per 5 s of scenario at most.
2. **Triggers** (section 3.4, layer 2; first match gives the reason logged): `start` / `seek` (the engine built again
   from the start plan: updated at once at its instant); `ship` (an own-ship change instant passed since the last
   check: the attitude commands, impulses, burn start and end, [D] #50: the scenario change instants the radar may know);
   `turn` (the ship's attitude in inertial space, or any volume's frame seen from the ship, turned by
   `trigger_turn_deg` since the last update, 6 #1; a limb frame's depression counted the same; this also catches a
   burn turning the velocity / RTN / limb frames); `body` (a body of `surfaces_at` moved by `trigger_body_deg` or
   changed its apparent radius by `trigger_body_dist_pct`, or appeared / disappeared, 6 #2; the Sun's motion in the ship
   frame is the attitude's, already in `turn`); `load` (the measured non-search load of a face, ReuseMeter's window,
   moved by `trigger_track_load_pct` of the face's load since the last update, 6 #4: the margin reuse g reads it);
   `sky` (a background sky or relief result finished since the last update: its age falls at the next check rather
   than at the period, [D] #51); `period` (`update_period_s` since the last update, 6 #3). A body or jammer entering
   or leaving a volume is a relative move: it is caught by `turn` / `body` within 1 deg, the jammers by the period.
3. **The update** (`RealTimePlans.check` -> `HotPlans.update`): LiveMission.update(mission at t) -> engine_plan ->
   FastEngine.hot_update. **Unchanged plan, no rebuild** (11.6 point 3): the live plan's signature (per volume its
   status, its live plan's digest, the scan object kept by the ScanKeeper, its faces' figures; the relief codes, the
   moves, the margin reuse g, the false alarms per bin) is compared with the plan in play; equal: the engine is left
   as it is (no flatten, no adopt, no tables), the update logged "unchanged".
4. **Sky age and the pace** (#30). The age shown is the age of the sky in use: [D] #52, the scenario time since the
   sky result in use STOPPED being the present one (the first update at which the volume's inputs differed from that
   result's), the oldest over the volumes and the background relief; 0 while every result is the present one's. (RT-4
   counted the time since the result's inputs instant, which also counts the time the sky was still valid: on
   TEST_MOON_VELOCITY_FRAME the Moon held a result for 60 s, a re-adoption then showed 60 s at once, and the 60 s rule
   would have stopped the play at x1 at every re-adoption.) The Player shows it in the radar's state line, amber
   (`tokens.CAUTION`) beyond `sky_age_warn_s` = 30 s; between updates it grows with the play (age at the update + time
   since). At an update whose sky age passes `sky_age_slow_s` = 60 s, the update WAITS for the volume's background job
   (and, when that job was for older inputs, for the newest inputs too): the play stops there for that wall time, the
   clock's achieved pace falls and the pace badge says so (T4: the pace slows rather than the fidelity drops). The
   same rule headless.
5. **Played = headless.** One code path: `RealTimePlans` (sim/radar_run's setup builds it for the Player and for the
   headless run), `check` at the same instants, `take` after every played step (the margin reuse's meter). The
   updates' instants and the engine's response to a given plan are identical; the background sky / relief results
   arrive by wall time (their worker thread), so a played run and a headless one are bit-identical when no update
   used a stale result. `sky_background` false ([D] #53) computes every sky in the update (always fresh, age 0): the
   deterministic reference, played = headless bit for bit. The headless option `--speed X` sets the rate cap's speed
   and paces the run at x X at most (wall sleeps), so that its background sky sees the Player's wall time.
6. **Start and seek.** The engine is built on the start plan as today: the RULES LIGHT plan of t = 0 kept in its
   cache next to the work file (computed once when missing, as RULES LIGHT online does). Its search plan is replaced
   at once by the live plan of the start (trigger `start`); only its tracking / scheduler / compute sections are
   carried by the live plans ([D] #44 validated: the tracking budget is 68-105 s cold: 105 s measured on the live plan
   of TEST_MOON_RV_MANOEUVRE at t = 0, 13 December 2026). A seek rebuilds the engine from the start plan (M8) and the
   live plan of the new instant is adopted at once; the margin reuse's meter starts again (its window is of the run
   before the seek).
7. **A volume the live plan adds** (11.6 point 2). A volume planned OK with no entry in the carried tracking section
   gets its entry from `radar/track/tracking.budget` on a mission and a result of that volume alone, computed in a
   background process ([D] #54, the budget's own code; 100 s order) and merged into the carried section at the first
   update after it ends (its confirmations start then; until then its detections are not confirmed, as before).
8. **False alarms per bin** (user, 13 December 2026, 11.6 point 1). `engine_plan` keeps per live volume its false
   alarms per pointing per scan bin (`_fa_by_bin`: independent cells x the bin's Pfa, RT-5's formula); the engine
   gives each pointing of that volume its own bin's value (`FastEngine._derive`), no longer the face's mean over its
   pointings (the total per revisit is the same; the false alarms now fall where the thresholds are lower). The
   tracking budget's values stay for the volumes of plans that are not live.
9. **The model choice.** `tool.display.rt.player_model` ([D] #48): `realtime` (default), `mission_plans` (the current
   set; none: RULES LIGHT online, said as before), `light_online`. The Player's Tools > Radar model lists the three
   (mission plans greyed without a current set); a choice restarts the radar on the open file with that model at the
   instant shown. `sim/radar_run.prepare(model=None)` keeps the former automatic rule (the headless default, the
   tests); `--model realtime | plans | light` chooses headless.
10. **What the Player says.** The radar's state line (RADAR STATUS, the plan's lines): the model first
    (`REAL-TIME MODEL`, `MISSION PLANS <kind>`, `RULES LIGHT ONLINE`), then for the real-time model the last update
    (instant, reason, wall time, unchanged or adopted), the number of updates, the sky age (amber beyond 30 s), and
    "pace slowed: sky" while an update waited. The real-time updates are not marked on the timeline (one every 10 s
    at least: the marks would hide the events); the start is. The popup "No current mission plans" is said only when
    the mission plans were chosen and there are none.

Status (14 December 2026): RT-6b (section 13) changed two points of this design. Point 1: an update triggered at a
check instant is only requested there; it is computed in a worker and adopted at a later check instant (t + lag,
13.2 point 3); the start, a seek and a driver without `request` stay synchronous. Point 2: the `sky` trigger is now
"the update adopted used a stale sky or relief" (13.2 point 7); the counts of finished background results
(`BackgroundSky.finished`, `BackgroundRelief.stats["finished"]`) are still kept but no trigger reads them.

### 12.3 Values ([D] proposals; all `tool.display.rt`, outside the values stamp)

| # | Variable | Proposal [D] | Reason |
|---|---|---|---|
| 1 | `trigger_turn_deg` | 1 deg | 6 #1; applied to the attitude and to every volume frame seen from the ship (a burn turns the velocity frame without an attitude change) |
| 2 | `trigger_body_deg`, `trigger_body_dist_pct` | 1 deg, 2 % | 6 #2; the mission plans use 2 deg, the sky's reuse 0.5 deg / 2 % (a body moved by 1 deg is adopted again by the live sky: the plan may change) |
| 3 | `update_period_s` | 10 s | 6 #3; also the rerank period of #23 and the meter's window (#45): the margin reuse and the spacing re-ranked at that pace |
| 4 | `trigger_track_load_pct` | 10 % | 6 #4, of the face's measured load (time on air S + Ku), on the non-search part |
| 5 | `rate_cap_per_s` | 20 per wall second, counted in scenario time (speed / 20 between two updates) | 6 #5; deterministic (played = headless at the same speed) |
| 30 | `sky_age_warn_s`, `sky_age_slow_s` | 30 s, 60 s | user decision #30 (validated) |
| 48 | `player_model` | `realtime` | RT-6: the Player's default becomes the real-time model; the mission plans stay an analysis tool (6 #21) |
| 49 | `check_step_s` | 0.5 s | the triggers' grid at x1: a 10 deg/s turn is seen within 5 deg (relattice_deg); at x100 the rate cap gives 5 s. A check costs a navigation message, the frames and a table read (tens of microseconds) |
| 50 | `trigger_ship_events` | on | the own ship's commands are the radar's knowledge (never the future: a command is seen at its instant); a burn's start and end, an attitude command's start |
| 51 | sky ready trigger | on (no key) | the background result is taken at the next check instead of up to 10 s later (replaced by RT-6b, 13.2 point 7: the instant depended on the wall clock) |
| 52 | sky age | time since the result in use stopped being the present one | 12.2 point 4 |
| 53 | `sky_background` | true | #30: the sky in the background; false: computed in the update (fresh, deterministic) |
| 54 | `added_volume_budget` | true | 12.2 point 7; false: no confirmation for such a volume (RT-5's behaviour) |

### 12.4 As built (13-14 December 2026)

| Piece | Where | What |
|---|---|---|
| The real-time "planner" | `radar/loop/replan.RealTimePlans` | the check grid (`next_check`: the first instant at or after t not checked yet, on max(check_step_s, speed / rate_cap_per_s), the own ship's change instants inserted), `check(engine, t, apply)` (the triggers of 12.2 point 2 against the state of the last update: the frames of the attitude and of every volume's frame seen from the ship from the radar's navigation, `frames.sector_matrix`; the bodies of `surfaces_at`; the meter's non-search time on air per face; the background results finished; the period), the update by `HotPlans.update`, a compact log entry per update (instant, reason, wall time of the live plan and of the hot update, adopted or unchanged, sky age, wait for the sky, volumes OK), `take`, `poll`, `reset` (seek), `close`; `ship_change_instants(sc)` ([D] #50); `PLAYER_MODEL`, `SKY_AGE_WARN_S` read at import |
| Played = headless | `radar/loop/player.RadarPlayer.set_planner`, `advance_to`, `restart`, `_take`; `sim/radar_run.run(model="realtime", speed=)` | the player splits its steps at the check instants and checks there (inside the tick, under its lock: an update's wall time is the play's, the clock's pace says so); a restart (seek) resets the planner and adopts the live plan of the new instant at once; the headless loop runs `run_to(next_check)` then `check`, the meter fed by the steps' callback; `--model realtime --speed X` (X: the rate cap's speed and the run paced at xX at most; 0: as fast as it goes, no cap) |
| The update | `radar/rt/play.HotPlans` | `plan_signature` (per volume status, live plan digest, faces, the ScanKeeper's scan object, the relief, the moves, the margin reuse, the tracking entries): equal to the plan in play, the engine is left as it is ("unchanged"); `background` (`sky_background`): `BackgroundSky` + `BackgroundRelief`, else `LiveSky` + `_InlineRelief` (fresh); `max_age_s` (`sky_age_slow_s`) given to the background sky; `reset` (seek: a new meter); `_ask_budgets` / `_carry` ([D] #54: `_budget_job` in a process of its own, merged at the next update); `finished()` (the "sky" trigger); `apply`: the hot update to use (`RadarPlayer.hot_update` in the Player, which keeps its display memory) |
| Sky age, the wait | `radar/rt/livesky.BackgroundSky.get(..., max_age_s)` | the age is the staleness of [D] #52 (`_asked`: per volume the inputs asked and their first instant; `_lost_at`); beyond `max_age_s` the get waits for the running job, then for a job of the newest inputs when that one was older (`stats["slowed"]`, `stats["slow_s"]`); `finished` counts the results; `BackgroundRelief.stats["finished"]` likewise |
| False alarms per bin | `play.fa_by_bin`, `engine_plan` (`_fa_by_bin`), `FastEngine._derive`, `radar/loop/plan.played` | each pointing of a live volume takes its own bin's false alarms per pointing; `played()` now divides a live plan's false alarms (per face and per bin) by the margin reuse g as it does the tracking budget's (RT-5 left them undivided: with g > 1 the live false alarms per look were g times too many) |
| The model choice | `sim/radar_run.prepare(model=)`, `Setup.model`, `Setup.replanner`; `ui/common/radar_process.run(..., model)`, `radar_layer.activate(..., model)`, `RadarLayer.model()`; `ui/gui/player_window` (Tools > Radar model; File in the classic look) | `realtime` starts on the RULES LIGHT plan of t = 0 (cached) and adopts the live plan at once; `light_online` ignores the mission plans and says nothing; `mission_plans` (and None, the headless default) the former rule |
| What the Player says | `ui/common/sim_view` (RADAR STATUS, the plan's lines), `_plan_marks` | the model first; for the real-time model the last update (number, instant, reason, ms, adopted / unchanged), "sky age N s" (amber, `tokens.CAUTION`, beyond 30 s; growing with the play between updates), "pace slowed: N s waiting for the sky" (orange) after an update that waited; one timeline mark at the start; the "No current mission plans" popup only when the mission plans were chosen |
| A scan laid again | `play.ScanKeeper.relaid`, `engine_plan` (`_relaid`), `FastEngine.hot_update` | the volumes whose scan the live plan laid again at this update (not kept, not kept turned): their pointings in play -- the reused ones too ([D] #43) -- get their volume-frame directions from the new plan's attitude, so they are turned from now on from it (found on TEST_MOON_RV_MANOEUVRE: after the 90 deg turn, the inertial whole sphere's reused pointings were turned from the attitude of t = 0, 530 looks lost per second on face 2; with it 5 per second, as before the turn) |
| Tests (named, not run) | `tests/test_rt.py` `test_rt6_*` (9); `test_rt30_...` adapted to [D] #52; `tests/test_physics.py::test_every_parameter_is_read_by_the_code` builds a `RealTimePlans` | see the tests' docstrings; first run in the full test pass of 14 December 2026 (bbf2bc3): `test_rt6_a_scan_laid_again_is_turned_from_the_present_attitude` failed (4 looks lost with and without `_relaid`), the other eight passed |

Status (14 December 2026, RT-6b): the rows above describe RT-6. Since RT-6b, `HotPlans` no longer computes the update
itself: `background` (`BackgroundSky` + `BackgroundRelief`, else `LiveSky` + `_InlineRelief`), `max_age_s`,
`_ask_budgets` / `_carry` (with `_budget_job`) belong to `play.LiveComputer`, which `HotPlans` runs in its worker
(13.4); `HotPlans.finished()` is gone (the "sky" trigger of 13.2 point 7 replaced it); `RealTimePlans` no longer
compares finished background results.

### 12.5 Measured (14 December 2026, headless, main PC) and open points

User, 14 December 2026: the [D] values of RT-6 (12.3) validated; next, before RT-7: the live updates off the critical path (adopted at a fixed later instant) and a tolerance on the live sky's inputs after a turn.

Headless plays (`sim/radar_run.run`, the same code path as the Player), one at a time:

| Play | Model | Wall | Updates (reasons) | Update wall time (median / p95 / max) | Sky age (mean / max) | Lost by rotation (faces) | Confirmations | Tracks |
|---|---|---|---|---|---|---|---|---|
| TEST_MOON_RV_MANOEUVRE 0-120 s, x10 | real-time | 78 s | 37 (start 1, turn 20, period 6, sky 5, load 4, ship 1), 26 adopted | 0.90 / 2.86 / 7.09 s (the start: live 6.55 s + hot 0.54 s) | 6.9 / 38.5 s | 0 / 307 / 714 / 283 | 1 confirmed / 583 rejected | 1 opened |
| TEST_MOON_RV_MANOEUVRE 0-120 s, as fast as it goes | RULES LIGHT online | 372 s | 2 (period at 60 s: 92 s of re-plan; attitude at 71 s: 228 s) | - | - | 1934 / 387 / 3827 / 399 | 1 / 1506 | 1 opened |
| TEST_MOON_VELOCITY_FRAME 0-300 s, x10 | real-time | 341 s (110 s of it the uncached RULES LIGHT plan of t = 0) | 44 (period 20, sky 18, load 5, start 1), 41 adopted | 4.57 / 6.72 / 16.0 s | 6.8 / 20 s | 0 | 0 / 587 | 0 |

- The real-time model follows the 90 deg turn of TEST_MOON_RV_MANOEUVRE update after update (20 "turn" updates at the 0.5 s grid's pace, about 1 s each), where RULES LIGHT online re-plans once in 228 s of wall time: 2.4 times fewer looks lost by rotation and 2.6 times fewer rejected confirmations, the same track.
- The pace rule (`sky_age_slow_s` 60 s) never acted in these plays (slow_s 0); the amber sky age (30 s) was reached after the turn (the inertial and velocity volumes move a little at each update, every update asks a new mask, 12.2 point 4).
- A scan laid again at an update is now turned from the new attitude (12.4, "A scan laid again"); before that fix the same play lost 29341 looks on face 2 after the turn (2650 per 5 s instead of 25).
- The Player built offscreen: Tools > Radar model with the three choices, the real-time model checked by default; a choice restarts the radar on that model.

Open points:

1. TEST_MOON_VELOCITY_FRAME (4 volumes): an update takes 4.6 s of wall time (median), inside the play's tick: at x10 the play held about x1.3 (225 s of play for 300 s of scenario). The rate cap bounds the number of updates, not their cost; an update off the critical path (the engine playing the plan in force meanwhile, played = headless kept by adopting at a fixed later instant) or a cheaper live allocation is the next lever.
2. The sky age grows after a turn because a volume that moved a hair asks a new mask (the key holds the mask): a tolerance (a result held present while the volume turned less than, say, 0.5 deg) would keep it near 0. To frame.
3. One segmentation fault in four real-time plays of TEST_MOON_RV_MANOEUVRE (at t = 71.5 s, after the turn; not reproduced in the next three, with faulthandler on in the last ones). Probably in a native part (numba / the background sky's thread); to watch in the Player.
4. The tracking section of a volume relieved by the live plan comes from the RULES LIGHT plan of t = 0 (12.2 points 6, 7); a volume added later gets its budget at the next update after `tracking.budget` (about 100 s of a process on TEST_MOON_RV_MANOEUVRE).
5. Played = headless is exact while every update uses fresh sky results; a stale background result depends on the wall time (the sky's thread), so two plays agree bit for bit only when no update used a stale one (`sky_background = false`: always fresh, slower).
6. `played()` now divides a live plan's false alarms by g (12.4): an RT-5 bug fixed, plays with g > 1 have fewer false alarms than before.

## 13. RT-6b framing (14 December 2026): live updates off the critical path, sky tolerance after turns

The two levers of 12.5 open points 1 and 2 (user, 14 December 2026: "go", before RT-7). Framed before coding; every
new value is a [D] proposal with its reasoning (13.3).

### 13.1 Purpose, inputs, outputs, what it does not do

| | |
|---|---|
| Purpose | (a) A live update triggered at scenario time t is computed in a worker of its own while the engine goes on playing the plan in force, and adopted at a fixed later scenario instant t + lag, the same in the Player and headless (played = headless). If the result is not ready when the play reaches t + lag, the play waits for it there (the pace slows, never the instant). (b) The background sky of a volume is taken as the present one's while the volume turned less than a tolerance since that result was computed |
| Inputs | the state at the request instant t: the mission at t (truth/engine.mission_at, deep=False, computed by the play), the tracking sections of the plan in play, the margin reuse's measured events up to t, the seed; the speed asked (the lag) |
| Outputs | the engine hot-updated at t + lag (FastEngine.hot_update with the heavy part already prepared); per update in the log: instant asked, instant adopted, wall time in the worker, wall time on the critical path (commit), wall time the play waited, error when there is one |
| Does not | change the live allocator, the triggers' thresholds or the check grid; queue several updates (one in flight, later triggers coalesced into the next); abort an update under way (a trigger during it waits for its adoption); make an update cheaper (only where and when it is computed); change anything for the mission plans or RULES LIGHT online models |

### 13.2 Design

1. **Split of an update.** `request(t)` (play side, cheap): the mission at t, the carried tracking sections, a copy of
   the margin reuse's meter; sent to the worker. The worker (`radar/rt/play.LiveComputer`): LiveMission.update,
   the meter's g, engine_plan (the scans), the plan's signature, then, when the plan changed, the part of hot_update
   that does not touch the running engine (`fastengine.prepare_update`: the mission resolved, the new FastScheduler
   flattened, the look tables). `commit` (play side, at the adoption instant): FastScheduler.adopt, the Pointer, the
   per-pointing arrays only.
2. **The worker.** [D] #55: a process of its own (one, kept for the run: it holds the live libraries, sky layers,
   scans and the background sky's thread). A process rather than a thread: the engine's kernels and the allocator
   both hold the Python interpreter lock, a thread would only interleave them. The same code runs in a thread or in
   the caller (`update_worker` = thread / sync), with the same results.
3. **The lag** ([D] #56-#58, #61). `lag = clip(speed x update_lag_wall_s, update_lag_min_s, update_lag_max_s)` of
   scenario time, the adoption at the first check-grid instant at or after t + lag. It depends on the speed asked, as
   the rate cap does (6 #5): at a given speed the instants are fixed, so played = headless (`--speed`); it is read at
   the request (a speed change does not move an adoption already fixed). The floor covers x1 and headless "as fast as
   it goes" (speed 0); the cap bounds how old a plan's inputs can be at its adoption: beyond it the play waits (pace
   slows rather than fidelity drops, decision #30's principle). The start and a seek adopt at once (lag 0, waited
   for): there is no live plan in force then.
   **Urgent updates** (added after the first measurement, 13.5): the own ship's command, or a turn at a manoeuvre's
   rate (angle since the last request over the time since it at least `update_urgent_turn_dps`; the orbit's drift of
   the frames is not), take the floor lag: during a turn the play waits for the fresh plan, as before.
4. **One in flight.** At the adoption instant the update is committed, then the triggers are evaluated against the
   state at its REQUEST (what moved during the flight is seen) and the next request may leave at that same instant.
   While a non-urgent update is in flight only the urgent triggers are watched (on the check grid): one of them firing
   brings the flight's adoption to that instant (waited for) and asks its own.
5. **Seek, restart, model change, stop.** A seek discards the result in flight (never adopted), resets the worker's
   scan keeper and meter and requests the live plan of the new instant (the worker takes one job at a time: the new
   one starts when the old one ends). A model change or a stop closes the planner: the worker process is terminated,
   never waited for.
6. **Errors.** An exception in the worker, a dead worker process (a crash of a native part) or an update older than
   `update_timeout_s` of wall time ([D] #59: the worker then killed) is surfaced: the update's log entry carries the
   error, the Player's radar state says "live update failed", headless prints it; the plan in force stays, the next
   trigger starts a new worker. Never a hang.
7. **The "sky" trigger** (12.2 point 2). The count of finished background results was read across threads at any
   moment: the instant of a "sky" update depended on the wall clock. Now: an adopted update that used a stale sky or
   relief (age > 0) asks a new one at its adoption instant.
8. **Sky tolerance** ([D] #60, 12.5 open point 2). `BackgroundSky.get`: a result is the present one's while the
   volume's requirement, RX option, adopted sky and relief code are those of the result and the volume turned less
   than `sky_turn_reuse_deg` on the faces since the result's inputs (compared with the result's frame: the error never
   accumulates beyond the tolerance); age 0. The synchronous live sky (`sky_background` false, the deterministic
   reference and the equality runs) stays exact.
9. **Two sky slots per relieved volume** (found while measuring, 13.5). The background sky kept one slot per volume:
   the two requests of an update for a relieved volume (in full, then relieved) overwrote each other, the first one's
   sky was never computed again and its age grew with the time between updates. The slot is now per (volume, relieved
   or not).

### 13.3 Values ([D] proposals; all `tool.display.rt`, outside the values stamp)

| # | Variable | Proposal [D] | Reason |
|---|---|---|---|
| 55 | `update_worker` | `process` | 13.2 point 2; `thread` or `sync` for comparison |
| 56 | `update_lag_wall_s` | 3 s | the wall time an update is given at the speed asked (x10: 30 s of scenario); measured update 0.8 s (1 volume) and 6 s (4 volumes) |
| 57 | `update_lag_min_s` | 1 s | floor in scenario time, and the lag of an urgent update: two check steps, a 10 deg/s turn within the 5 deg of `relattice_deg` twice over |
| 58 | `update_lag_max_s` | 30 s | cap in scenario time: the oldest inputs a plan may have at its adoption; the age beyond which the Player already flags the sky (#30). 60 s (with 6 s of wall time) reaches x10 on 4 volumes (13.5) |
| 59 | `update_timeout_s` | 300 s of wall time | the longest legitimate update seen is the start's (7-16 s) and a whole tracking-free library build; 300 s only catches a hung worker |
| 61 | `update_urgent_turn_dps` | 0.2 deg/s | above the frames' orbit drift (0.03-0.07 deg/s in low orbit), well below a commanded turn (several deg/s) |
| 60 | `sky_turn_reuse_deg` | 0.5 deg | "about 0.5 deg" (user told, 14 December 2026); the value of the body reuse (#12) and of the relief's (RT-4): the sky's keep raster off by less than this at its edges |

User, 14 December 2026: #56 and #58 validated, lag 3 s of wall time capped at 30 s of scenario (status V; 6 / 60 s, x9.7 on VELOCITY_FRAME with inputs up to 60 s old, not taken). Then the same day #55, #57, #59, #60 and #61 validated as proposed (status V): every RT-6b value is V.

RT-PERF, user 15 December 2026 ("Go avec ces valeurs", status D): after the speed-ups an update still takes 4.7-7.6 s
on TEST_MOON_BASIC; with 3 s / 30 s the play held at every update (x0.54 at x1, the load and sky triggers asking one
every 3 s). Now `update_lag_wall_s` 8 s, `update_lag_max_s` 80 s (a plan's inputs up to 80 s old at its adoption at
x10) and `update_min_spacing_s` 10 s (load and sky wait that much scenario time after the last update asked, kept
until then; the other triggers are not held). Measured (tools/rt_play_probe.py): x1 fluid after the start (updates
adopted 8 s after their request, none waited for); x10 held after the start (x5.5 over 60 s with the 27 s start).

User, 14 December 2026 (documentation review): the values still [D] after the go of #23-29 and the validation of #31 set V: `rerank_period_s` (#23), `library_positions_span` (#27), `split_res_deg` (#28), `sky_coarse_body_deg` and `sky_coarse_step_lam_d` (#31).

### 13.4 As built (14 December 2026)

| Piece | Where | What |
|---|---|---|
| Prepare / commit | `radar/loop/fastengine.prepare_update`, `FastEngine.hot_update(..., prepared=)` | the resolved mission, the new FastScheduler and the look tables built without the running engine; `hot_update` without `prepared` calls it itself (same code) |
| The computer | `radar/rt/play.LiveComputer.compute(job)` | LiveMission, the meter's g (on `ReuseMeter.state()`), engine_plan, plan_signature, prepare_update, the added volumes' budgets; the live plans (`_rt`: library, mask) are stripped from what is returned |
| The worker | `radar/rt/play.HotPlans.request / ready / commit` | `process` (spawn, one worker, marked so that it stops with its parent; faulthandler on), `thread`, `sync`; an error or a dead process or `update_timeout_s` passed: the record's `error`, the worker dropped, the next one asked with fresh scans |
| The lag, the urgency | `radar/loop/replan.RealTimePlans` | `lag_s`, `adopt_at`, `urgent`, `ready`; a driver without `request` stays synchronous; the "sky" trigger is now "the update adopted used a stale sky or relief" (the count of finished background results, read across threads, made the instant depend on the wall clock) |
| The play | `radar/loop/player.RadarPlayer.advance_to` | at an adoption instant not ready, waits outside the lock within the tick's budget and returns: the play holds there, the pace shown falls |
| What the Player says | `ui/common/sim_view` | "update N of t = a s (...) adopted at b s"; "live update failed (...): plan kept" |
| Headless | `sim/radar_run` | the same RealTimePlans; an update's line gives its instants and the wall time waited |
| Sky | `radar/rt/livesky.BackgroundSky` | `turn_reuse_deg` (`_near`: the relief must be the same code, or its own turned with the volume); the slot per (volume, relieved) |
| Tests (named, not run) | `tests/test_rt.py` `test_rt6b_*` (6); `_Hot` and `test_rt6_triggers_turn_body_period` adapted to the new "sky" trigger | first run in the full test pass of 14 December 2026 (bbf2bc3): the six passed |

### 13.5 Measured (14 December 2026, headless `--model realtime --speed 10`, main PC, one run at a time)

Before = RT-6 (82ca0fc); after = RT-6b with the values of 13.3. "Critical path" = what the play itself spends on an
update; "held" = what the play waited for the worker (start excluded). Achieved speed = scenario over the run's wall
time, the start's update included (8-19 s, unchanged in nature).

| | RV_MANOEUVRE 0-120 s before | after | VELOCITY_FRAME 0-300 s before | after | after, lag 6 / 60 s |
|---|---|---|---|---|---|
| Run wall time | 77 s | 43 s | 182 s | 76 s | 48 s |
| Achieved speed (start excluded) | x2.0 | x3.4 | x1.8 | x5.1 | x9.7 |
| Updates | 36 | 15 | 40 | 10 | 5 |
| Critical path, median / total | 0.75 / 32 s | 0.018 / 0.3 s | 3.98 / 142 s | 0.14 / 1.1 s | 0.13 / 0.5 s |
| Play held for the worker | - | 12 s | - | 34 s | 8 s |
| Worker time per update (median) | - | 0.83 s | - | 6.2 s | 6.3 s |
| Sky age, mean / max | 8 / 48 s | 4 / 10 s | 8 / 20 s | 6 / 30 s | 0 / 0 s |
| Lost by rotation per face | 0/307/754/290 | 0/269/1000/260 | 0 | 0 | 0 |
| Confirmed / rejected, tracks opened | 1 / 574, 1 | 1 / 592, 1 | 0 / 582, 0 | 0 / 580, 0 | 0 / 592, 0 |

- First measurement, before the urgent rule (lag 10 s for every update): RV_MANOEUVRE lost 8252 looks on face 2 (one
  "turn" update for the whole manoeuvre). With it: 10 updates during the turn, 1000.
- Without the rate condition, the orbit's drift (1 deg every 20-35 s on VELOCITY_FRAME) cut every 60 s flight short.
- On VELOCITY_FRAME the sky tolerance does not act (no volume turns on the faces): its sky is recomputed because the
  bodies are adopted again (0.5 deg of `sky_body_reuse_deg`), and the worker's time is mostly the surface columns
  (about 3 s of 5) slowed by the background sky's thread.
- The Player's path: see 13.6 point 1.
- RV_MANOEUVRE with numba bounds checking (its own cache): no index error.

### 13.6 Open points

1. Checked once by script on TEST_MOON_RV_MANOEUVRE 0-75 s with the sky computed in the update (deterministic):
   the Player's path (ticks of 33 ms of budget) and the headless loop make the same updates at the same instants, the
   same looks and pointings, the same losses (401 / 399 detections: the two engines of the script shared the stateful
   oracle); longest tick 0.13 s; a seek with an update in flight drops it; a killed worker is reported
   (`BrokenProcessPool`) and replaced; no process left after close. Not seen on screen: the user's check in the Player.
   Since: in the Player started by the launchers (pythonw, no stderr) the worker's faulthandler broke the pool at the
   first update; fixed (f5b36d0: the native-crash stack goes to `cache/radar/rt/update_worker_faults.log` when there
   is no stderr) and checked in the Player by the user (14 December 2026: the updates pass).
2. At x10 on 4 volumes the play still waits (x5 with the proposed values): a plan is adopted every 30 s of scenario
   instead of every `update_period_s` (10 s), which the lag now exceeds; 6 s / 60 s reaches x10 with plans up to 60 s
   old. A cheaper update (surface columns) is the other lever.
3. The segmentation fault of 12.5 point 3 is not reproduced nor explained. What changed around it: the live model's
   computing and its background sky now run in another process than the engine; a worker that dies is reported and
   replaced instead of taking the play with it; faulthandler prints its stack (on stderr, or in
   `cache/radar/rt/update_worker_faults.log` when the Player runs without one).
4. Played = headless still needs fresh sky results (12.5 point 5): with `sky_background` true a stale result, hence
   the "sky" trigger and the plan, can depend on the wall time. The added volumes' tracking budgets (merged when they
   end) too.
5. The worker process holds the live libraries and sky layers: the memory of the engine process moves there, plus one
   Python interpreter; not measured.

## 14. Compute limits in the live choice (PROC-B, V6.59.0, user 14 December 2026)

The live choice (`radar/rt/allocate.volume_plan`) applies the planner's compute rule with the planner's own helpers
(`optimizer.compute_need`, `optimizer.plan_in_compute`, `compute.stretch_rule`; `Decision_journal.md`, entry of
14 December 2026): per face processing, memory traffic and coherent buffers <= 0.9 of the capacities
(`compute.load_max_frac`, `memory_bw_max_frac`, `memory_max_frac`), shared between the volumes of a face in proportion
to their positions on it (`optimizer.compute_shares` on the live masks, `radar/rt/mission.py`, passed as
`volume_plan(share=, nulled=)`; kept out of the library key and of the relief key). The plan of every candidate stays
cached as before (key + revisit); its compute check runs at every update on the waveforms it uses (cached dwell
costs), and a plan re-solved without the inadmissible waveforms is cached per shares. No admissible waveform holding
the range: the revisit is stretched (`rr_s`, `compute_limit` DEGRADED "compute"), up to `compute.rr_stretch_max`, else
NOK "compute" with the least costly waveform; the volume's result carries `rr_target_s` = the revisit planned.
Limitations: the library's ranges stay those of the revisit asked when the revisit is stretched (the loads follow the
stretched revisit, the ranges do not); the face-level re-plan of decision 8 runs in the exact / LIGHT runs only.
Coded, not run.
