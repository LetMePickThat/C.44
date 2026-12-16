# Tracking domain of interest (DI): tracks live outside the search volumes

Status: framed and coded (opened 9 December 2026; DI-0 to DI-4 done 9 December, tracking in the play SK-F and
characterisation G coded 12-13 December, sections 6-7). Decisions of the user: `Decision_journal.md`, "Phase 6,
9 December 2026 (night): tracks live outside the search volumes, domain of interest". Steps DI-0 to DI-4 below; every variable is
asked to the user before coding.

**Terms.** A track updated by Ku looks (mode "ku" in the code) is said to be in **active tracking** (user, 15
December 2026); a track held by the S search's detections is in **TWS** (track while scan). An **ORT** (own RV
track, user 16 December 2026) is the track of an RV the ownship fired: section 8.

## 1. Principle (user, 9 December 2026)

A search volume says where tracks **form**, not where they **live**. A track of interest is kept when it leaves the
volume that formed it, inside a global **domain of interest** (DI); first version: a sphere around the ship, its
radius in the radar configuration. Track parameters (update period, accuracies, priority) are common to every volume,
a function of a **threat score** of the track (to be framed by the user: supposed class from radar characterisation,
kinematics, ...; never identity). A track is dropped when it leaves the DI, plus an automatic cut-off for tracks too
costly or of very low threat. Each new track is allocated dynamically (unused resources, or by degrading the search).

**Role of the exact calculation** (user): the user defines the scenario and the radar configuration, then runs it;
the exact calculation is a **slice** at a moment T = x the player picks, its inputs the results at T = x-1 of the
real-time approximate model: the radar's own **estimate** (track file; Truth only on the oracle side), giving a
**complete verdict** (search planned again under the tracks' load, revisits held). Never a supposed population.
The operator's peak `n_targets` per volume is kept for now (sizing check of the preparation).

## 2. Inventory DI-1: where the model assumes "a track lives in its volume" (9 December 2026, read only)

Today a volume's tracking is a list of **range brackets** (`sector["tracking"]`: r_min_km, r_max_km, n_targets, rr_s,
angle_zone_deg, range_acc_m, vr_acc_mps, pd_update, p_discrimination). Its targets are the volume's class
(`optimizer.sector_target(sec)`: RCS, Swerling), spread over the faces and scan angles **like the volume's search
positions** (`share = gr["pos"] / p_all * n_targets`), in the volume's environment (jammer, clutter, sky).

| Where | What it assumes | Note |
|---|---|---|
| `infra/mission.py` (header, `_SECTOR_DEFAULTS_NEED`, checks ~l.114, ~l.373) | the brackets are a key of each sector | file format of every mission (test missions, scenarios) |
| `radar/track/tracking.py` `sector_budget` (~l.1462, AT ~l.1622-1745) | per bracket: tracks spread like the search positions, Ku update looks at the bracket's ranges, the volume's class and environment, initiation in the start bracket (`_start_bracket`), losses / re-initiation | the core of the change |
| `radar/track/tracking.py` `budget` (~l.1955) | per volume, per face sums; Ku frequency per volume; peak view (`PEAK`) | |
| `radar/track/tracking.py` confirmation (same function, before AT) | the confirmation of a detection in its volume | **stays per volume**: detections form there |
| `radar/plan/scheduler.py` `_classes` (~l.80-123) | initiation / track-update classes per volume and bracket, `tracks_face` | offline scheduler, timelines |
| `radar/plan/montecarlo.py` (~l.692, 765, 807, 1457) | arrivals and track states per volume / bracket | |
| `radar/plan/allocation.py` (~l.78, 119-134, 458) | track demand per volume (P3), `tracks_tenable` | priorities, shedding |
| `radar/plan/margin.py` (~l.101, 393-406) | reallocation search / tracking per volume and bracket, `tracks_face` | P7 `realloc_mode`, "degrading the search" exists here |
| `radar/plan/validation.py` (~l.153-215, 323) | verdict lines per volume and bracket (tracks held, unreachable) | the slice's complete verdict |
| `radar/estimate/cost_estimate.py` (~l.236-250, 567-598), `radar/estimate/cost_profile.py` (~l.445-470) | fast estimate: track split per volume like its positions, peak per bracket | |
| `radar/plan/compute.py` (~l.209-243), `infra/report.py`, `radar/estimate/diagnosis.py`, `radar/track/repoint.py` | per-volume track figures (compute load, report, diagnosis) | |
| `ui/common/prep_tab.py` (~l.57, 1405-1464) | bracket editor inside each volume | operator interface |
| `ui/common/results_tab.py` (~l.131, 485, 773, 932) | track results per volume and bracket | |
| `radar/loop/schedule.py` (~l.229), `radar/loop/outcome.py` (~l.164) | RMPv2: the plan's track classes (E1 reserved load until R3) | R3 real tracks: they follow Truth anywhere |
| tests: `tests/test_physics.py` (~58 places), `tests/testbench.py`, `tests/impact_report.py`, every test mission | brackets per volume | large snapshot impact expected |

## 3. Steps

| Step | Content | State |
|---|---|---|
| DI-0 | close V6.53.8 (N3, refreeze, reference cases, push) | **done** 9 Dec 2026 |
| DI-1 | inventory above | **done** 9 Dec 2026 |
| DI-2 | threat score and common track parameters | **done** 9 Dec 2026 (section 3 bis) |
| DI-3 | full framing with the user: DI (centre, radius), cut-offs (cost, threat), dynamic allocation, the slice from the live state, how each method represents it (exact slice, fast estimate, real time recalibrated), file format and migration of the missions, model version | **done** 9 Dec 2026 (section 3 bis) |
| DI-4a-g | coding: threat score, level parameter sets and DI radius, domain and cut-offs, track file and cost of a track, peak of tracks and migration, scheduler / allocation / verdict, exact slice, fast estimate, GUI | **done** 9 Dec 2026 (sections 3 ter, 3 quater, 5; decision journal 14-24) |
| DI-4h | tests of the physics, N3, refreeze, reference cases, MODEL_VERSION 6.54.0 (the user's OK, 9 Dec) | **done** 9 Dec 2026 (N3 48.7 min, refrozen, reference V6.54.0) |
| DI-4i | documentation (this file, roadmap, decision journal), the user's on-screen check | **done** 9 Dec 2026 (on-screen check OK, user) |

## 3 bis. DI-2: threat score (decided by the user on 9 December 2026, every value [D], refined after the MVP)

Inputs of the user (9 December 2026): supposed characterisation (debris = decoy < generic = ST < ship << RV),
relative velocity (closing more threatening than opening), passing distance (closer more threatening), manual or
CMS classification (friendly = neutral < pending < unknown < suspect < hostile; the source does not matter to the
scheduler). Added by the user's choice ("everything"): time to the closest approach, uncertainty of the passing
distance, manoeuvre / acceleration detected, separation event, jamming emitted by the object, confidence of the
characterisation, designation for an engagement and kill assessment, hostile origin.

Structure proposed (classic threat evaluation: capability x intent x opportunity), every input read on the track
ESTIMATE, a deterministic function: the same score in the real-time model, the exact slice and the fast estimate.

1. **Capability C** (nature): class weights w_c; C = (1 - lam) x sum_c p_c w_c + lam x max(w_c, p_c >= p_min)
   (lam: weight of the worst plausible class against the expected one, the confidence of the characterisation).
2. **Intent I**: identity weight w_id, raised by behaviour cues in a noisy OR:
   I = 1 - (1 - w_id) x prod_k (1 - b_k x f_k), cues f_k in [0, 1]: manoeuvre (test statistic of the acceleration),
   jamming emitted, separation (decays as exp(-t_since / tau_sep)), hostile origin.
3. **Opportunity O** (kinematics, ship frame): t_cpa = -(r.v) / |v|^2, d_cpa = |r + v t_cpa|; prudent distance
   d* = max(0, d_cpa - k_sig x sigma_dcpa); proximity P = 1 / (1 + (d* / D0)^2); urgency U = 1 / (1 + t_cpa / T0);
   O = P x U when closing (t_cpa > 0), O = rho_open x 1 / (1 + (|r| / D0)^2) when opening (t_cpa <= 0). The closing
   speed acts through t_cpa.
4. **Score** S = max(C, c_min)^a_c x max(I, i_min)^a_i x max(O, o_min)^a_o, a_c + a_i + a_o = 1 (weighted
   geometric mean: each factor counts, the floors keep a debris on a collision course above zero).
5. **Overrides**: designated for an engagement: S = 1 (fire-control quality); kill assessment in progress: S >= s_ka;
   friendly or neutral: S <= s_friend (unless a collision course, d* < D_coll).
6. **Threat levels** L0-L9 (10, user) by thresholds on S, with a hysteresis h (no flapping); each level has its track parameter
   set (update period, angular zone, range and radial-velocity accuracies, Pd of an update, priority rank inside P3),
   in `radar_system.toml`.
7. **Cut-offs**: dropped when it leaves the DI; when S < s_drop for t_drop; when its cost (Ku time and energy per
   second for its level's quality) exceeds kappa x S (cost per unit of threat). Never below a level marked protected
   (the top levels, designated).

**DI-2c decided by the user (9 December 2026)**: (1) the weighted geometric mean of C, I and O with floors; (2) **10
threat levels** (L0 to L9), each with its track parameter set, thresholds on S with a hysteresis; (3) the cut-off
cost > kappa x S (with S < s_drop for t_drop, protected levels never cut).

**DI-2d group 1 decided by the user (9 December 2026)**: class weights w_c debris 0.10, decoy 0.10, generic 0.30,
ST 0.30, ship 0.50, RV 1.00; lam = 0.5, p_min = 0.20; identity weights w_id friendly 0.05, neutral 0.05, pending
0.40, unknown 0.50, suspect 0.75, hostile 1.00. Levels (DI-2e, kept): only L0 and L9 set by hand, the levels between
generated by an interpolation law (geometric for periods and accuracies), each level editable.

**DI-2d groups 2-4, DI-2e and the cut-off values (user, 9 December 2026: "apply every suggestion, on every step of the
threat model; we aim at the MVP and refine afterwards, on complete scenarios, by measuring the models")**. Every value
below is a first value [D], to be measured and refined once the MVP runs:

| Group | Variable | Value |
|---|---|---|
| 2 cues | manoeuvre: z = abs(a) / sigma_a, f = 0 below z0, 1 above z1, linear between | z0 = 3, z1 = 6, b = 0.6 |
| 2 cues | jamming emitted in the track's direction: f = 1 | b = 0.8 |
| 2 cues | separation: f = exp(-t_since / tau_sep), mother and daughter tracks | tau_sep = 60 s, b = 0.5 |
| 2 cues | hostile origin (CMS): f = 1 | b = 0.7 |
| 3 kinematics | proximity scale D0 (P = 1/2 at a passing distance D0) | 50 km |
| 3 kinematics | urgency scale T0 (U = 1/2 at t_cpa = T0) | 300 s |
| 3 kinematics | prudent distance d* = d_cpa - k_sig x sigma_dcpa | k_sig = 2 |
| 3 kinematics | opening factor rho_open | 0.2 |
| 4 assembly | exponents a_c, a_i, a_o | 1/3 each |
| 4 assembly | floors c_min, i_min, o_min | 0.05 each |
| 4 assembly | designated for an engagement | S = 1 |
| 4 assembly | kill assessment in progress: S >= s_ka | s_ka = 0.8 |
| 4 assembly | friendly / neutral cap s_friend, unless d* < D_coll | s_friend = 0.1, D_coll = 1 km |
| levels | 10 levels: L_k for S in [k/10, (k+1)/10), L9 includes S = 1; hysteresis h (S must pass a threshold by h to change level) | h = 0.03 |
| levels | rank inside P3: the level (L9 served first) | - |
| levels | L9 (fire control): update period, angular zone (full width at +/-2 sigma), range accuracy, radial-velocity accuracy (1 sigma), Pd of an update | 0.5 s, 0.1 deg, 5 m, 2 m/s, 0.95 |
| levels | L0: the same | 20 s, 1.0 deg, 200 m, 50 m/s, 0.80 |
| levels | L1-L8: geometric interpolation of the period, zone and accuracies, linear of the Pd (today's default bracket 2 s / 0.2 deg / 10 m / 5 m/s / 0.9 sits near L6) | each level editable |
| cut-offs | cost c = max(Ku time fraction, energy fraction) of its face taken by the track at its level's quality; cut when c > kappa x S | kappa = 0.05 (5 % of a face at S = 1, 0.5 % at S = 0.1) |
| cut-offs | low threat: S < s_drop for t_drop | s_drop = 0.1, t_drop = 30 s |
| cut-offs | protected (never cut but by leaving the DI) | L8, L9, designated |

**DI-3a decided by the user (9 December 2026)**: the DI radius is a **mission parameter**, a user option in the
mission file (`global.di_radius_km`), set in the mission settings of the GUI; its default in
`[tool.mission_defaults]` of `radar_system.toml` (first value 3000 km [D]). A sphere centred on the ship.

**DI-3c to DI-3h decided by the user (9 December 2026, as proposed)**: (c) a new track takes the unused resources
(margin of the plan with no target present), else degrades the search if reallocation is allowed (P5 then P4, never
P1), else the unprotected track with the worst cost / S is cut; (d) the exact slice reads a state file at T = x-1
(per track: estimated position, velocity, covariance in the ship frame, class probabilities, identity, cues, score,
level, face; the plan in force, the resources engaged) and gives a complete verdict, each track a fixed Ku load at
its real geometry, the search planned again under it; (e) one track list in every method: exact slice (exact Ku
look per track, tracking.ku_look), fast estimate (Ku cost table per range and angle), real time (look tables),
recalibration (slice / real time per face); (f) the range brackets removed, each volume keeps `n_targets_peak` (sum
of its brackets' n_targets) and `peak_level` (L6) for the peak sizing check, missions migrated at loading, the GUI
bracket editor replaced by these two fields; (g) before R3 the slice is tested on track files written by the tests
(test inputs only); (h) MODEL_VERSION 6.54.0, N3 after DI-4d and at DI-4h.

Variables to fix with the user (DI-3): w_c (6 classes), p_min, lam, w_id (6 identities), b_k and the cue laws
(manoeuvre threshold, tau_sep), D0, T0, k_sig, rho_open, c_min / i_min / o_min, a_c / a_i / a_o, s_ka, s_friend,
D_coll, the level thresholds and h, the parameter set of each level, s_drop / t_drop, kappa, the protected levels.

## 3 ter. DI-4d framing (user, 9 December 2026, as proposed)

1. **Class sizing the Ku looks of a track**: among the plausible classes (p >= p_min), the one of smallest RCS
   (prudent: the look must detect the worst plausible case).
2. **Ku frequency of a track**: that of the volume that formed it (the track file carries its origin volume).
3. **Environment of a track** (sky, jammers, clutter): each track becomes a small virtual volume (a cap of its
   angular zone, in its direction, at its range, its sizing class, its origin volume's settings), priced by the
   existing code (sky, clutter, scan groups, `_track_update`) with one bracket of one target at its level.
4. **Peak sizing check** (preparation, no track): `n_targets_peak` targets at `peak_level` (L6), spread like the
   volume's positions, one bracket from 0 to the volume's range.
   With a track file (exact slice), only the remaining reserve: max(0, n_targets_peak - live tracks of the file
   born in this volume) (user, 9 December 2026, option b, DI-4j).
5. **Cut**: d1 track file format, track -> virtual volume, cost of one track (tests on test track files); d2
   `tracking.budget` (brackets -> peak bracket with migration at loading, tracks of the file added per face); d3 the
   consumers (scheduler, allocation, margin, Monte-Carlo, verdict), then N3 with the user's OK, MODEL_VERSION 6.54.0.

## 3 quater. DI-4 progress (9 December 2026)

DI-4a threat score, DI-4b level parameter sets and DI radius, DI-4c domain and cut-offs, DI-4d1 track file and the
cost of a track (`radar/track/trackfile.py`), DI-4d2 peak of tracks and migration of the brackets, tracks of the file in
`tracking.budget`, DI-4d3 scheduler, DI-4e exact slice (`radar/track/exact_slice.py`), DI-4f fast estimate
(`cost_estimate.fast_track_cost`, `track_file_demands`): done, decision journal items 14-22 (the choices marked
[D] there for the user's review). Next: DI-4g GUI (n_targets_peak / peak_level fields, DI radius), DI-4h N3,
refreeze, reference cases, MODEL_VERSION 6.54.0, DI-4i docs and the user's check.

## 4. Questions of DI-3 (collected on 9 December 2026, all answered in sections 3 bis, 3 ter and 5)

- DI: centre (ship), radius value, one per radar configuration (parameter file) or per mission.
- Cut-off: cost measure (Ku time / energy per update?) and its threshold; threat threshold (after DI-2).
- Dynamic allocation: order between unused resources and degrading the search; which search priorities may be
  degraded (P5 then P4 as the just need, never P1?).
- The exact slice: which state of the real-time model at T = x-1 it reads (track file, search state, resources), how
  it is handed over; the preparation's plans with no target present (just need) unchanged?
- Confirmation and initiation stay in the volume that formed the detection; hand-over of a track between faces.
- What the brackets become (removed, or kept only as the peak `n_targets` sizing check, Q3).

## 5. Design note: the model as coded (DI-4a to DI-4g, 9 December 2026)

### 5.1 Data and keys

| Where | Key / object | Meaning |
|---|---|---|
| `radar_system.toml [threat]` | weights, cue laws, floors, overrides, `n_levels` 10, `hysteresis`, `kappa`, `s_drop`, `t_drop_s`, `protected_from_level` 8, `peak_level` 6 | the threat model and the cut-offs, every value [D] |
| `radar_system.toml [threat.level_L0]`, `[threat.level_L9]` | period, angular zone, range and radial-velocity accuracies, Pd of an update | the two ends; the levels between interpolated (geometric, linear for the Pd); a level edited by its own section `[threat.level_Lk]` |
| `[tool.mission_defaults]` `di_radius_km` 3000 | default radius of the domain of interest | |
| mission `global.di_radius_km` | the mission's own radius (GUI: Domain of interest) | optional |
| volume `n_targets_peak`, `peak_level` | the peak of tracks of the volume (GUI: Tracks at the peak, Peak level) | replace the AT range brackets |
| volume `p_discrimination`, `track_rr_min_s` | kept from the former brackets | file keys |
| volume `tracking` | ONE derived bracket (marked `_peak`, from the shortest range of interest to the range, the level's parameters), never saved | read by every former consumer |
| mission `_track_file` (exact) / global `_track_file` (fast estimate) | the track file of a slice | internal, never saved |
| track file `radar-tracks/1` | per track: id, origin volume, position and velocity (ship frame), class probabilities, identity, cues, level so far, low-threat start | the radar's ESTIMATE at T = x-1, never Truth |

### 5.2 Modules

| Module | Role |
|---|---|
| `cms/threat.py` | score S = C^1/3 I^1/3 O^1/3 with floors and overrides, level with hysteresis, `level_params`, `di_radius_km`, `in_domain`, `protected`, `low_since`, `cut_reason`, `cost_per_threat` |
| `radar/track/trackfile.py` | track file (load, save, validate), `sizing_class` (smallest RCS among the plausible classes), `virtual_volume`, `track_cost` (the exact load of one track on its face at its level, `_track_update` of the volume budget; a level the filter cannot hold for the class served at the first higher level, `level_served`; since SINC-d C6b the cheapest tenable level at or above it) |
| `infra/mission.py` | `peak_bracket`, `migrate_tracking` (brackets -> peak at loading), `normalise_tracking` (also at the start of `optimizer.run`), `strip_derived` (save) |
| `radar/track/tracking.py` | `track_file_loads` (every track priced, tracks over processes, cut-offs), loads added per face in `budget` (`track_file_energy`, `track_file_ku_time`, report `track_file`) |
| `radar/plan/allocation.py` | a demand per kept track: tier `P3 track Lk` (may degrade the search: protected, or realloc_mode PRIO_TRACK) or `P4' track Lk (after the search)` |
| `radar/plan/scheduler.py` | a P3 update class per kept track, ranked by level, before the burn-through P3' |
| `radar/plan/validation.py` | a verdict row per track: held OK, dropped by the policy OK, cut for resources DEGRADED (NOK if protected), beyond the Ku reach ALERT |
| `radar/track/exact_slice.py` | `exact_slice(mission, track_doc, plan=None)`: price, admit (protected, level, cost / S; unused resources, else the search degraded when allowed, else cut), plan the search again under the admitted tracks, complete verdict |
| `radar/estimate/cost_estimate.py` | `fast_track_cost` (the exact update under a cold sky on a table filled as the tracks come), `track_file_demands`, peak brackets in the live estimate (`_with_peak`), the tracks of a file kept in the nominal view |
| `ui/common/prep_tab.py` | Tracks at the peak / Peak level in the Volume window, Domain of interest in the mission settings |

### 5.3 One track list in every method

| Method | Cost of a track | Allocation | State |
|---|---|---|---|
| Exact slice | `trackfile.track_cost` at its geometry (sky, clutter, jammer of its direction) | `allocation.solve` with the track demands, the search planned again | coded, tested on test track files |
| Fast estimate | `cost_estimate.fast_track_cost` (cold sky; 1.00-1.21 x exact on 8 cases) | the live rule with the same demands | coded; environment gap measured in SINC, jammer and T_sys of the direction added (SINC-d C456, V6.55.0) |
| Real time (RMPv2) | look tables (to come) | the online scheduler | not coded: R steps (since 12 December 2026 the tracks are real tasks in the play, section 6) |
| Recalibration fast / slice (DI-3e) | - | - | after the MVP |

### 5.4 Choices marked [D] for the user's review (decision journal 14-24)

Brackets migrated as the sum of their tracks, the largest p_discrimination and the shortest rr_min_s; "reallocation
allowed" read as realloc_mode PRIO_TRACK; tiers of the track demands; admission order; Ku frequency and confirmation
choice made without the tracks; Monte-Carlo on the brackets only; no further cut of a track partly served; grid of
the fast track cost table (1 deg, 2 %, state 25 % at the time; since SINC-d, `[tool.display.track_cost]` of `radar_system.toml` since 14 December 2026: scan angle rounded up on 0.5 deg, range up on 1 %, the filter's steady state shared on a range rounded down on 1 %, T_sys up on 0.1 dB per 1 deg direction cell); files on disk not rewritten. Accepted by the user: the
infeasible-level rule (option 1, item 23), the speed of the track cost (option a, item 18).

### 5.5 Known limits (for the sincerisation pass SINC after R1, item 25)

- Cost of one exact track about 15 s (90 % in the filter's steady state, `steady_pd`): a faster `steady_pd` after
  the MVP.
- The fast track cost ignores the surface clutter (no effect measured, SINC-d); the sky noise of the track's direction
  (D5) and the origin volume's self-protection jammer (D4) are taken since V6.55.0.
- The real-time engine drops a track out of the domain of interest since SK-F (`radar/loop/track.py`: `di_km` from `cms/threat.di_radius_km`, end "dropped" OUT_OF_DOMAIN, the TrackManager of the play via `radar/loop/confirm.py`); engine tracking never compared with the plan.
- Confirmation and initiation stay in the volume that formed the detection; the hand-over of a track between faces
  is the face of its present direction (no hysteresis between faces).
- Since (14 December 2026): the fast track cost takes the jammer and the T_sys of the track's direction (SINC-d
  C456, V6.55.0; the clutter still out); the play has real tracks dropped out of the DI (section 6.4, point 8).

## 6. SK-F framing: tracking in the play, threat levels from the CMS, TWS, L10 (user, 12 December 2026)

Accepted by the user on 12 December 2026 (every value [D], refined after the MVP by measurement).

### 6.1 Who decides the threat level
- **The radar never decides a threat level.** The CMS judges the threat from the radar's information
  (characterisation, probable class, kinematics, proximity) and gives each object a level; the radar only
  **consumes** the level of each track to choose its tracking mode. The identity, the class and the proximity
  judgement are the CMS's.
- `cms/threat.py` (the DI-2 model of 9 December) is therefore **CMS logic**: in the play it sits behind a CMS
  interface (`cms/cms.py`), the only channel through which a level enters the radar.
- **Provisional CMS** (until the real one, gap G): the threat model of 9 December plus an L10 rule (see 6.3), its
  values CMS parameters. It evaluates **every 1 s**; its answer reaches the radar **0.1 s** later. The radar sends
  its own estimates only (position, velocity, accuracies, characterisation), never Truth.
- **A new track starts at L4** (active Ku tracking, the prudent choice) until the CMS's first answer.
- The plan side (DI track file, exact slice) already reads a level per track: it is the CMS's level.

### 6.2 Tracking modes by level
| Levels | Mode | Updates |
|---|---|---|
| L0-L3 | **TWS** (track while scan, S band) | the S detections of the search passes associated with the track |
| L4-L9 | **active Ku tracking** | dedicated Ku update looks at the level's period |
| L10 | active Ku tracking, **close hostile RVs** | as L9, update period **0.1 s** (to be removed if too costly) |

- A TWS track holds only if the revisit of its volume is at most its level's period (**B1**); otherwise it is
  served in Ku. A TWS track that **leaves its search volume switches to Ku tracking**.
- The plan applies the same rule (**C**): the TWS tracks (L0-L3) cost no Ku time in the DI track loads and the exact
  slice (`radar/track/tracking.py`, the allocation).
- L1-L8 stay interpolated between L0 and L9; L10 is its own section `[threat.level_L10]` (L9's values, period
  0.1 s), protected like L8-L9.

### 6.3 L10 in the provisional CMS
The CMS gives L10 to a track at L9 whose RV class is plausible (`p_min`) and that it judges close: range under
100 km or closest approach within 10 s [D] (CMS values; the real CMS may replace the rule). Back to L9 when one
condition no longer holds (the levels' hysteresis).

### 6.4 The tracker in the play (F1-F12)
1. One track manager shared by both engines (`radar/loop/track.py`), wired like the confirmations (each update a task
   injected in the face's queue; the Python engine the reference; same tracks in both engines).
2. Opening: a successful confirmation opens a track; initial state from its measures (Ku direction and range,
   radial velocity), transverse uncertainty from the volume's sizing class (never an identity).
3. Filter: a constant-velocity Kalman filter (6 states, inertial axes centred on the ship), the manoeuvre noise of
   the sizing class (`trackmodel.manoeuvre`), vectorised: microseconds per update.
4. Level: the CMS's (6.1), L0-L10.
5. Updates: L0-L3 TWS (S detections of the search, rule B1); L4-L10 a P3 Ku look at the level's period from the
   face that sees the predicted position then (natural hand-over), the plan's Ku waveform of the origin volume, the
   Ku confirmation's outcome law; a TWS track out of its volume goes to Ku.
6. Miss: a Ku update without detection retried once at the next cycle; lost after **3 consecutive misses** or when
   the predicted angular uncertainty exceeds **2 beamwidths**; in TWS, lost after 3 revisits of its volume without
   an associated detection.
7. Association: an S detection in a track's gate updates it (TWS) and is not confirmed again; gate = the larger of
   3 sigma of the innovation and one beamwidth (the known-plot rule), nearest neighbour; two objects closer than a
   beam are one plot.
8. Drop: out of the domain of interest (3000 km by default) or the low-threat cut-off (`s_drop`, `t_drop_s`); no
   admission control (gap B); levels >= 8 served before the search, the others after.
9. The plan's reserved initiation and update loads no longer drawn (they are real); burn-through stays reserved
   (until gap I).
10. Player: tracks with their velocity vector, coloured by level, TWS / Ku told apart; counters (tracks,
    updates/s, losses); position error against Truth in the Truth view; radar journal version 5.
11. Tests `tests/test_track.py`: one target held 120 s within 3 sigma, hand-over between faces, loss of a vanishing
    target, no re-confirmation of a tracked target, both engines equal, TWS / Ku switching.
12. Out of this version: multiple hypotheses, track split (the merge of duplicates was coded since, TM-1, 13 December 2026: `radar/loop/track.py`, `tool.loop.track_merge_p` / `track_merge_cycles`), characterisation (G, coded since, section 7), real CMS, deception
    verification, adaptive revisit.

### 6.5 As coded and tested (12 December 2026, late evening)

- The position update is linearised at the predicted position (range along the predicted direction, the two
  transverse offsets across it): a Cartesian point measure carried the S angle error (about a kilometre across at
  300 km) into the range (metres along) and the Ku range gate (a few metres) then rejected the echo.
- The fast engine keeps a track event beyond its round pending (it jumped to it without judging the looks between).
- A level raised by the CMS brings the next Ku update forward to the new period.
- Initiation, user's choices (12 December 2026, values [D]):
  a. the Ku confirmation look that sees the echo gives the opening measure (Ku direction accuracy, range, radial
     velocity);
  b. a new Ku track's first update `tool.loop.track_init_dt_s` = 0.2 s after its opening (or its level's period if
     shorter): two Ku fixes close together give its transverse velocity;
  c. a Ku update whose predicted angular uncertainty exceeds `tool.loop.track_cluster_hpbw` = 0.25 Ku beamwidth is
     sent as the confirmation's cluster (its beams, EIRP and duration).
- Tests `tests/test_track.py` 6 / 6 (the hand-over target on a straight line across the face boundary; a target
  circling the ship at constant range needs 22 m/s2, beyond the sizing class's constant-velocity noise).

Also decided the same day (applied after the N3): the known-plot gate of the confirmation takes a floor of one S
beamwidth (`max(3 sigma, 1 HPBW)`, the E14 merge rule; a radial 3-sigma gate on two axes leaked about 1 % per
comparison).

## 7. G: radar characterisation and the CMS's classes (user, 12 December 2026; coded 13 December 2026)

The radar measures, the CMS judges (6.1): the track report carries the radar's measures and no class; the CMS
returns the level and, for the display, its probable classes. Values [D].

### 7.1 G1, radar characterisation (`radar/loop/track.py`, `radar/loop/confirm.py`)
- S RCS of each associated S detection: its SNR less the radar's own constant at that range, scan and offset (the SNR
  of a 0 dBsm echo), the mean range / Doppler / velocity losses added back, the estimate's noise of n samples
  (a generator of its own: the confirmations' draws unchanged). The partition beam's TX loss is not added back (a
  detection keeps the small draws): about -2 dB of bias at high SNR, a V7 weakness (Roadmap V7 table).
- Ku RCS of each Ku update: the echo's apparent RCS scaled by the measured over the mean SNR (the detection
  statistic).
- The last `tool.loop.char_rcs_window` = 10 values per band: mean, spread, count.
- Manoeuvre statistic: the normalised innovations of the last `char_nis_window` = 5 updates summed against the
  chi-square quantile `char_nis_p` = 0.99 (ratio > 1: detected), and its Gaussian-equivalent z for the threat model.
- Speed and its 1 sigma.

### 7.2 G2, class probabilities by the CMS (`cms/cms.py` `classify`)
- Bayes over the `[targets.*]` library less `cms.class_excluded` (ST: a simulation and test object, never a class
  the radar meets; user, 13 December 2026), equal priors, every CMS tick, floor `cms.class_floor` = 0.01.
- RCS per band against the class's (its mean over the aspect table, spread = the class spread and the aspect spread),
  the RCS spread against the class's fluctuation (SW0 steady, SW1/2 5.6 dB, SW3/4 3.5 dB, plus
  `cms.class_meas_sd_db` = 1 dB of measure), a manoeuvre once seen penalises the unpowered classes and a speed above a
  class's v_close penalises it (`cms.class_eps` = 0.01: a penalty, not a veto).
- The probabilities feed the capability of the threat score and the L10 rule.

### 7.3 G3, behaviour by the CMS
- The manoeuvre z feeds the intent's manoeuvre cue.
- Separation: a track first seen within `cms.sep_window_s` = 10 s of its birth and within `cms.sep_km` = 5 km of a
  track already known: the separation cue on both.
- Identity `cms.default_identity` = pending (user, 13 December 2026: a track is pending as long as neither the CMS
  nor the operator has adopted another identity; unknown is a result of the identification process). The track,
  its label and its S and Ku plots are drawn in the colour of that classification.
- Manual classification (MANUAL-ID, user 14 December 2026): the operator classifies a track by hand (TAC DISP
  right-click: friendly, hostile, suspect, neutral, unknown, or removed); `ProvisionalCMS.set_manual` keeps it per
  track and it overrides the CMS's own identity in the threat scoring from the next evaluation (`Verdict.manual`,
  `Verdict.system_identity`); a merge keeps the kept track's, else takes the merged one's; a dropped track loses it.
  Each action is applied at the engine's instant and recorded with it (`radar/loop/operator.py`,
  `<work file>.operator.json`); `sim/radar_run.run(operator=)` replays them at their instants (played = headless) and
  the radar journal (version 7, `op.*`) keeps those applied. The label shows `hostile M`.
- Manual characterisation (MANUAL-CHAR, user 14 December 2026): the operator gives a track its class by hand (TAC
  DISP right-click, submenu "Characterisation": the classes the CMS can propose, `cms.manual_classes()` = the target
  library minus `cms.class_excluded`, today GENERIC, RV, SHIP, DEBRIS, DECOY; or removed);
  `ProvisionalCMS.set_manual_class` keeps it per track and that class at 1.0 replaces the CMS's class probabilities
  from the next evaluation (`Verdict.class_manual`, the CMS's own in `Verdict.system_probs`): it feeds the threat
  score (class weight), the L10 rule's class test, the tactical symbol and the label. The radar itself never reads
  it (track revisit per class, allocation, filter: the radar's own sizing class). Same merge, drop, record, seek and
  headless replay rules as the identity; operator file version 2 (`{"t_s", "track", "kind", "value"}`, kind
  `identity` or `class`; version 1 still read); radar journal version 8 (`op.kind`, `op.value`; version 7's
  `op.identity` read as kind `identity`). The label shows `RV M` in place of `RV 0.81`.

### 7.4 G4, display
- The track label: `T7 L9 KU RV 0.81` (the most probable class and its probability, after the CMS's first answer).
- The data box: the tracks counted by probable class, the top-level track's three most probable classes.

### 7.5 Tests and limits
- `tests/test_track.py`: characterisation of a held target (RCS within 3 dB, no manoeuvre on a constant velocity),
  classification cases (decoy, RV, debris, the floor, the speed penalty), the classes reaching the tracks, the
  separation and manoeuvre cues.
- Out of this version: length from the Ku resolution, depolarisation, the RV's optics, deception verification,
  operator classification, the CMS as a process of its own.

### 7.6 Open: track continuity through a manoeuvre (user, 13 December 2026, next session)
- At OBJ-1's first manoeuvre (TEST_MOON_RV_ATTACK) several tracks are opened on the one object (duplicates).
- When the original track (T0) is lost for a newer one (T6/7/8), its number jumps and the classification, the
  CMS's classes and the operator's work on the object are lost with it.
- To frame: the manoeuvre gate and re-association before opening, the merging of duplicates, the hand-over of
  identity and classes from a lost track to the one that takes its object.
- **Status (13 December 2026)**: studied in `Track_manoeuvre_study.md` and coded as its step TM-1 (manoeuvre gate,
  manoeuvre detection, duplicate merge, re-offer, re-acquisition of a lost track keeping its number; section 9 there);
  open: TM-2 (ownship translation) and TM-3 (separations, closely spaced RVs).

## 8. ORT: own RV tracks (user, 16 December 2026; proposal O1-O9 accepted, coded as ORT-1..4)

The KKVs the ownship fires become **ORT** (own RV track). The radar never knows which body a track is: the CMS
designates an ORT from what the ship knows of its own fire (its fire control's log: instant, number of RVs, block;
`RadarInputs.own_launches`, built from the scenario run, the live launches included, the cancelled ones left out).

- **Correlation (option A)**: a track the CMS sees for the first time is given to an ownship launch when it was born
  at most `cms.ort_window_s` (30 s) after it, is closer than `cms.ort_range_km` (300 km), opens (r . v > 0) and lies
  on the side of the launch block (`cms.ort_block_side`: ship y > 0 for +Y, < 0 for -Y; block auto: not checked); at
  most n tracks per launch, the earliest launch with room first, the tracks in their birth order (deterministic:
  played = headless). Option B (the RVs' states sent back by the data link) done since by ORT-H (section 8.1).
- **O1-O2**: an ORT is tracked in Ku with the parameters of `cms.ort_level` = L6 (period about 1.7 s), never the top
  level nor L10; its level is not computed (no threat score: NaN).
- **O3**: never dropped by the CMS (no low-threat cut-off); still dropped out of the domain of interest or lost by
  misses; shed under load as an L6 track.
- **O4-O6**: identity friendly ("AMI") and class `cms.ort_class` (RV) imposed by the system; the operator's
  classification, characterisation and Force / Prohibit Active Tracking refused (greyed in the track menu).
- **O7**: a merge keeps the ORT only between two ORTs; an ORT merged with another track (or another track merged into
  it) is evaluated as any track again ("own RV track ended"), and never hands its identity or classes over.
- **O8**: a lost track kept for re-acquisition (D10) keeps its ORT.
- **O9**: "ORT" in the track's label and Info, the friendly identity.

Code: `cms/cms.py` (`ProvisionalCMS._own_rvs`, the fixed verdict, `Verdict.ort`), `radar/loop/track.py`
(`Track.ort`, `_mode_for`, the refusals, the merge rule, the snapshot's `ort`), `sim/radar_run.own_launches`;
tests `tests/test_track.py::test_ort_given_by_the_launch_correlation`, `test_ort_in_ku_operator_refused_and_merge_ends_it`.

### 8.1 ORT-H: hybrid own RV tracks (user, 16 December 2026; E1-E4 / P1-P5 / A1-A4 / D1-D4 accepted wholesale, V6.66.0)

The launch correlation above gives a **provisional** ORT; the uplink makes it **confirmed**.

- **E1-E4**: every RV the ownship fires sends its own state on the uplink from its ejection (a "drop" when it no longer
  exists), with the friends' period and noise; its message carries `own: True` (the fire control knows the link
  numbers of its own RVs; the receiver reads it as sent) and `level` = `cms.ort_level`. Link numbers are given at a
  sender's first listing and never change (`sim/datalink.UplinkSource.number`). Radar journal v17: `ul.own`.
- **P1-P5**: at first sight the launch window as above, but the **most recent** launch with room first (P2); a launch's
  place given back when its ORT ends, is merged or is withdrawn (P3); the ORT's refusals hold while provisional (P4);
  a provisional ORT never associated with an own RV's link object is withdrawn after an own RV's motor burn
  (`sim.rv_launch` motor_dv_mps / motor_accel_mps2, 12.2 s) then `cms.ort_confirm_cycles` (10 [D]) CMS cycles, 22.2 s
  today (P5 option b: the radar track lags the 25 g boost, the link test fails until burn-out; 11-15 s association
  delays measured in TEST_MOON_MASS_RAID, a 10-cycle delay withdrew 46 tracks for a second or two).
- **A1-A4**: the ORTs now enter the link test (UL-CORR); a track associated with an own RV's link object is a
  confirmed ORT whenever it happens (re-born and late tracks caught, no quota); a provisional ORT associated with
  another link object is withdrawn; a confirmed ORT whose link stops sending (the RV gone) stays one, one that no
  longer matches is provisional again (P5's delay restarts); the kept state is the link's (UL-CORR rule), a swap
  between close own RVs accepted.
- **D1-D2**: Info `own RV track: ORT confirmed (LNK nn)` / `ORT provisional (launch t = x s)` / `(LNK nn no longer
  matches)`; events "own RV track" (why: the state), "ORT confirmed", "ORT provisional", "own RV track ended" (why:
  the withdrawal's reason).

Measured (diagnostic, TEST_MOON_MASS_RAID, 5 salvos of 12 RVs to 160 s, with the 10-cycle delay): of the samples of
tracks within 20 km of an own RV and older than 5 s, 85 % confirmed, 11 % provisional, 5 % not ORT (before ORT-H, 52
of 110 such tracks were never ORT). Code: `cms/cms.py` (`_own_rvs`, `_first_sight`, `_ort_release`, `ort_state`,
`ort_info`, `link_own`), `radar/loop/track.py` (`own_links`, `_correlate`, the verdict's events), `sim/datalink.py`
(`own_report`, `senders`, `number`); test `tests/test_track.py::test_ort_hybrid_provisional_confirmed_withdrawn`.

