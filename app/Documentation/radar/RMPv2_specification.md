# RMPv2, real-time test of a radar configuration: specification for the implementer

State: framing of 7 December 2026 (the user's decisions below). Each step R1 to R6 is framed with the user before it
is coded (every variable asked), then coded in small tasks, each ended by a commit and a push, with the tracker
(section 6) kept up to date so that a new session resumes at the first task not done.

**Status (14 December 2026)**: R0, R1 and R5-min are coded (section 6). R2 to R6 were not coded under these names:
their content is followed by the radar skeleton gaps (`Radar_skeleton_gap_analysis.md`: online resource manager SK-B
for R2; Ku confirmation, tracking and characterisation SK-E, SK-F, SK-G for R3; validation SK-K and RT-7 for R6), by
the mission plans (`Mission_plans_specification.md`, 11 December 2026) and the real-time model
(`Realtime_pointing_model.md`, 13 December 2026, the Player's default) in place of the fixed plan of A2 and of R4's
preparation pack, and by the Radar Mission Player (section 10) for R5.

## 1. Purpose

In the game, the player configures the ship for a mission that will be played in the campaign:

1. **Scenario editor**: the player builds the reference scenario from the briefing.
2. **RMPv2, scenario loaded**: the player builds the radar configuration (the mission preparation, Pmiss). This is
   the **preparation stage**: everything heavy is computed here, without a duration limit (one or two hours are
   acceptable), the whole PC (CPU and GPU) being dedicated to it (the game engine, UE5, is not loaded then).
3. **Test**: the player plays the scenario in **real time, accelerated up to x100 if possible**, and sees how the
   configuration holds: the moments of detection, the automatic radar characterisation then the behavioural
   characterisation (CMS), the consumption of the resources, etc.
4. **Two views** during the test: **Truth shown** (the real situation) or **Truth hidden**, a pure radar view: what
   the ship's CMS *understands* of Truth.

Why a new tool: the exact calculation is the best plan found at **one instant** (about 28 min on TEST_MOON_RV_ATTACK, several
minutes for the N3 cases), and the fast estimate still costs minutes per instant near a body (clutter); neither can
follow time. A real radar does not optimise in real time either: it executes prepared plans with a fast resource
manager. RMPv2 does the same: a heavy **preparation** stage, then a light **play** stage.

## 2. Decisions (the user, 7 December 2026)

| Point | Decision |
|---|---|
| T1 tool | **RMPv2**, a new tool in the V6 repository with a **shared core**: `radar/`, `sim/` and `radar/loop/` are reused, not copied |
| T2 reference | **RMP is kept untouched** as the reference (git tag `avant-RMPv2-2026-12-07`); a real-time need that rewrites a part of the core is added **beside** the present code, never replacing RMP's exact path; the frozen snapshots and the N3 guard RMP |
| T3 speed | real time wished, acceleration **up to x100** if possible |
| T4 pace not held | the play **slows down and shows it** (the fidelity is kept, never lowered to hold the pace) |
| T5 preparation | no duration limit (one or two hours acceptable); the whole PC, GPU included, is available during the Pmiss |
| T6 fidelity | the play stage within **+/-10 %** of the exact calculation (resources per face), checked on witness instants; the exact calculation stays the arbiter |
| T7 test outputs | live views (Truth / CMS), resources, and a **log** of the session |
| T8 one engine | the steps 6.4-2 to 6.4-6 of `Radar_in_the_loop_specification.md` are **absorbed** into RMPv2: one engine, designed for real time from the start, with two modes: **played** (RMPv2, x1 to x100) and **headless at full speed** (`sim.radar_run`, writing the radar journal; tests, validation). 6.4-1 (interface, rebuilt plan, oracle, journals) is the base and stays as coded |

### 2.1 Changes to the decisions of 6.4 (6 December 2026)

| 6.4 point | Was | Becomes |
|---|---|---|
| Q1 mode | deferred run, a live mode later | live play in RMPv2 **and** the headless mode writing the journal (A1) |
| Q3 plan | the Pmiss plan at `t_nav_s` held fixed for the whole run | kept **for R1**; the choice of the prepared plan by instant comes with R2 and R4 (A2) |
| Q6 run time | no target for the exact mode, a real-time light mode later | real time is the target (T3, T4) |

Unchanged: Q2 (look by look, fast tables), Q4 (search, then Ku confirmation, then tracking), Q5 (friendly objects
detected like the others), I1 to I7, O1 to O4 (the radar never reads Truth; no identity given to the radar).

## 3. Architecture

| Stage | When | Role | Duration tolerated |
|---|---|---|---|
| **Preparation** (R4) | when the player builds or changes the configuration | heavy calculation: the plans (exact calculation) at the instants of the scenario, the waveform library per volume, frequency and angle, the SNR tables, the clutter maps along the trajectory; a preparation pack kept next to the mission | 1 to 2 h |
| **Play** (R1-R3, R5) | during the test | online resource manager with the existing rules (priorities P0-P4, shedding P5 then P4, just need), each look read in the tables, the oracle answers, online confirmation, tracking, radar characterisation and CMS | microseconds per look |

Order of magnitude: up to a few thousand looks per second of scenario; at x100, 1e5 to 1e6 looks per second, that is
about **1 us per look**: compiled code (numba on the CPU first, the GPU only if x100 is not held).

Relation with `archive/Migration_fast_architecture.md` (12 November 2026, phase 0
done; superseded 14 December 2026): that study aims at the exact calculation itself in real time (x1e4). RMPv2 does not need it for the play (the
plans are prepared); its phases 1 to 3 would shorten the preparation stage (R4) and remain an option.

## 4. Steps

| Step | Content |
|---|---|
| R0 | reference tag of RMP, this specification, roadmap and decision journal |
| R1 | **look engine** (ex 6.4-2 and 6.4-3, real time): the online sequence of looks per face, the outcome of each look (SNR by tables, Truth RCS fluctuation, detection draw, false alarms), compiled, both modes |
| R2 | **online resource manager**: priorities, shedding, just need, the prepared plan chosen by instant, replanning triggers |
| R3 | **confirmation, tracking, characterisation** (ex 6.4-4 and 6.4-5): Ku confirmation, track initiation, updates, losses, multiple tracks, radar characterisation (from measurements only), then the CMS (behavioural characterisation) |
| R4 | **preparation stage**: plans and tables along the scenario (GPU if useful), the preparation pack, its signature |
| R5 | **RMPv2 playable**: clock x1 to x100, slow-down shown, Truth / CMS views, live resources (ex 6.4-6 display) |
| R6 | **log** of the session, then **validation** against the exact calculation (+/-10 % on witness instants) |

## 5. R1, look engine: decisions (the user, 7 December 2026, all as recommended)

| # | Point | Decision |
|---|---|---|
| A1 | modes | live play (RMPv2) and headless at full speed (radar journal), the same engine |
| A2 | plan | the plan at `t_nav_s` held fixed for R1 only |
| B1 | sequence of looks | an **online scheduler** with the present rules (greedy, priority then deadline, no preemption, recharge pauses: `radar/plan/scheduler.py` step 4.3 b), reacting to confirmations and tracks |
| B2 | search order | the real dwells of the scan order (step 4.3 bis), as in the Timeline |
| B3 | common slots | the common S / Ku slots per band (faces deaf in them) modelled look by look |
| C1 | SNR | by tables (exact R^4 scaling, off-axis gain, scan losses, Truth RCS); error tolerated against the full model **+/-0.5 dB** |
| C2 | RCS fluctuation law | **log-normal**, spread of the table cell (sdV / sdH) |
| C3 | correlation | **one draw per look** (scan to scan) in V1 |
| C4 | detection | the decision of the Monte-Carlo of 5.4 (exact Pd from SNR, Pfa, integration), drawn |
| C5 | false alarms | **Poisson draw per look** (Pfa x cells), range, Doppler and angle drawn in the cell |
| C6 | masking / dense scene | the structure masking (O3) as a loss on the SNR; the dense scene (polluted CFAR) deferred |
| C7 | random | reproducible session: one **seed** per session, changeable |
| D1 | reference scene | **TEST_MOON_RV_ATTACK** for the x1 and x100 measures |
| D2 | implementation | **numba on the CPU** first, the GPU only if x100 is not held |
| D3 | play clock | step of **50 ms** of real time (display refresh; the looks keep their exact instants) |

Values to put in `radar_system.toml` when R1 is coded (value, unit, status, source, date): C1 0.5 dB, C7 the default
seed, D3 0.05 s.

### 5.1 R1, points found in the code (the user, 7 December 2026, all as recommended)

| # | Point | Decision |
|---|---|---|
| E1 | Ku, confirmation and track load during R1 (real tasks only in R3) | kept as a **reserved load drawn as in the Monte-Carlo** (Poisson arrivals, `montecarlo._arrivals`), so the S search meets a realistic competition; replaced by real tasks in R3 |
| E2 | pointing with the fixed plan (A2) | the dwells stay fixed in the ship frame of `t_nav`; a volume tied to another frame drifts when the ship turns: **accepted for R1**, lifted in R2 |
| E3 | fluctuation of a body without a calculator file (approximate model of its class, no sdV / sdH) | the **Swerling of its class**: a Gamma power drawn per look, as the Monte-Carlo B5 |
| E4 | side of the fluctuation draw | **the world (the oracle)**, with the session seed: physics of the target, the radar never knows the spread; `Echo.rcs_dbsm` becomes the drawn value (meaning changed, structure unchanged) |
| E5 | position losses | the **real angle offsets** given by the oracle with the real TX / RX patterns replace the analytic position law; the range and Doppler straddles stay drawn per look (as 5.4) |

Reused as they are: the task classes per face and band (`scheduler._classes`), the scan-order dwells and their (u, v) (`scanorder.sector_scan`), the greedy rule with recharge pauses (`scheduler._timeline`, `montecarlo._greedy`), the look model per scan bin (`montecarlo.bin_model`: available SNR at the bin's range, samples, threshold from the Pfa, straddle samples), the exact decision (noncentral chi-square) and the Poisson false alarms (5.4), the oracle (6.4-1).

## 6. Tracker

| Task | Content | Files | State |
|---|---|---|---|
| R0 a | framing of RMPv2 (T1-T8), R1 decisions (A1-D3), this specification | this file | **done** 7 Dec 2026 |
| R0 b | roadmap, 6.4 specification (6.4-2 to 6.4-6 absorbed), decision journal | `project/Roadmap.md`, `Radar_in_the_loop_specification.md`, `project/Decision_journal.md` | **done** 7 Dec 2026 |
| R0 c | reference tag of RMP `avant-RMPv2-2026-12-07`, pushed | git | **done** 7 Dec 2026 |
| R1 a | the cut of R1 below and the points E1-E5 written here | this file | **done** 7 Dec 2026 |
| R1 b | **look tables**: at the session's start, one compact model per sector, face and scan bin from the rebuilt plan (`montecarlo.bin_model`), cached on disk next to the plan cache; test: the SNR of the tables against `bin_model` within C1 (0.5 dB) | `radar/loop/tables.py`, `[tool.loop] snr_table_tol_db`, test `test_look_tables_snr_within_tolerance` (`tests/test_loop.py`, passed) | **done** 7 Dec 2026 |
| R1 c | **online scheduler** per face and band: the same classes, the same rule, the common S / Ku slots (B3), the reserved load of E1; `advance(t)` gives the `Look`s (ship direction from (u, v), frequency, waveform, polarisation); test: the same sequence as the offline rule on the same tasks | `radar/loop/schedule.py` (`OnlineScheduler`: lanes per face and band, common slots in lockstep, a face filling its slot with the next ready tasks, Ku of a harmonic face out of the S slots, lattice shift every frame, calibration released every interval; `Look.waveform` = the plan reference `<sector>:<scan bin>`, `plan_ref` / `parse_plan_ref`), tests `test_online_scheduler_equals_the_offline_rule`, `test_online_scheduler_common_slots_and_harmonic`, `test_online_scheduler_on_a_plan` (passed) | **done** 7 Dec 2026 |
| R1 d | **Truth fluctuation, world side** (E3, E4): `rcs_truth` loads sdV / sdH; the oracle draws the log-normal RCS per look with the session seed (Swerling of the class without a file); `Echo.rcs_dbsm` = the drawn value | `truth/rcs_truth.py` (`Table.spread_db`: sdV / sdH weighed by the power of each polarisation), `truth/oracle.py` (`Oracle(..., seed)`: log-normal per look with the cell's spread, mean power kept; a class body a Gamma power of its Swerling shape; seed None = the mean, as 6.4-1), test `test_oracle_draws_the_rcs_per_look` (passed) | **done** 7 Dec 2026 |
| R1 e | **outcome of a look**, radar side: SNR = table + 40 log10(R_bin / R) + (Truth RCS - design RCS of the bin) - real off-axis loss (TX / RX patterns at the oracle's offsets, E5) - drawn straddles - structure masking (O3); exact decision (C4); false alarms (C5); `Echo.snr_db` filled | `radar/loop/outcome.py` (`Outcome.look`, `Detection`, `false_alarms_per_pointing`; a partition beam keeps its TX lattice loss drawn per look, its RX gain at the real offset), `radar/loop/interface.py` (`Echo.path_loss_db`: the structure's two-way loss given by the world, O3; `INTERFACE_VERSION` 2), `radar/loop/journal.py` (`JOURNAL_VERSION` 2), `truth/oracle.py`; test `test_outcome_of_a_look` (passed, with the whole `tests/test_loop.py`: 12 passed) | **done** 7 Dec 2026 |
| R1 f | **streaming engine** `Engine.advance(dt)` for both modes (A1); the headless mode (`sim.radar_run`) writes the looks and the detections in the radar journal (journal version raised) | `radar/loop/engine.py` (`Engine.advance(dt)`, `run_to`, scheduler advanced 2 R_max / c ahead so the slots of the returning echoes are known), `radar/loop/journal.py` (`det.*`, `JOURNAL_VERSION` 3), `sim/radar_run.py` (headless run to the end, seed, progress `<work file>.radar_progress.txt`), `[tool.loop] seed` 1 and `play_step_s` 0.05 s; test `test_engine_played_equals_headless` (passed, `tests/test_loop.py` 13 passed) | **done** 7 Dec 2026 |
| R1 g | **speed** on TEST_MOON_RV_ATTACK (D1, main PC, 100 s of scenario, 163 271 looks, 520 detections; engine init 38 s, preparation): pure Python first x2.7 (226 us per look, 86 % in the oracle recomputing the ship's attitude and every state per look); then (1) the oracle's batch `look_many` (vectorised pre-filter over the looks of a step, the exact `look` for the candidates only, identical answers and draws), (2) the scheduler's pointing geometry and next release cached, the harmonic slot check by bisection (it was quadratic), (3) B3 alignment: an idle face brings its next dwell (due within its dwell step) into the common slot (S slots 163 738 -> 41 140; slot share 0.80 % against 0.48 % in the model of 4.3 and 0.6 % of S load per face: to examine in R6, about 0.035 dB here): **x52** (1.9 s per 100 s: scheduler 1.28 s, oracle 0.60 s, outcome 0.34 s). Left: numba (D2) on the scheduler and the outcome to reach x100 | `truth/oracle.py` (`look_many`, `PREFILTER_*`), `radar/loop/interface.py` (`RadarInputs.oracle_many`, `INTERFACE_VERSION` 3), `radar/loop/engine.py`, `radar/loop/schedule.py` (`pull`, `align`), `sim/radar_run.py` (`--seed`, `--t-end`); tests `test_oracle_look_many_equals_one_at_a_time`, slots shared in `test_online_scheduler_on_a_plan` (`tests/test_loop.py` 14 passed) | **done** 9 Dec 2026 (section 9: numba fast engine, x113 played, x161.8 headless on the main PC; was x52 on 7 Dec, numba next). Fidelity (user, 7 Dec): search transmit time +24 % against the plan on TEST_MOON_RV_ATTACK = (A) the scan order read the 5-deg report bins (+12 %): fixed in the shared core, V6.53.3 (scan_tx_by_bin, N3 and refreeze 7 Dec); (B) the real lattice has more pointings off axis than the plan's analytic count (+3.5 to +12.6 %): option B1 (the plan counts on the real lattice) chosen, its cost and verdict effect being measured |
| R1 h | tests of R1 (run with the user's OK), values in `radar_system.toml` (C1 0.5 dB, C7 seed, D3 0.05 s), working notes, decision journal | `tests/test_loop.py`, `[tool.loop]` | **done** 9 Dec 2026 (18 tests passed in 39 s; the values were in `[tool.loop]` since 7 Dec) |
| R5-min | **minimal playable RMPv2 early** (user 9 December 2026: brought forward right after R1, before R2-R4): clock, Truth / radar view and raw detections on TEST_MOON_RV_ATTACK with the fixed plan (A2), enriched by each later step; framed with the user (section 10) | | **framed** 9 Dec 2026 (section 10), coded after R1 h and SINC; coded 10 Dec 2026 (R5m-a to R5m-f and R5m-h done, `project/MVP_progress.toml`); R5m-g, the user's on-screen check of the MVP: to do |
| R2-R6 | framed each in turn with the user | | not coded under these names (status at the top of this file) |

## 7. Open work handed over: option B1, the plan counts the search positions on the real lattice

Decided by the user, 7 December 2026 (project/Decision_journal.md, "Phase 6, 7 December 2026 (late)"); to be coded from the
OTHER machine (user, 8 December 2026). Everything needed is in the repository; nothing lives only on the main PC.

**Why.** The engine replays the real scan lattice (radar/plan/scanorder.py, step 4.3 bis); the exact calculation counts the
search positions analytically (radar/plan/optimizer.positions_table: w dOmega / hexagonal cell per face and 1-deg scan bin).
The real lattice has more pointings, mostly at the edges and off axis where the pulses are longest: TEST_MOON_RV_ATTACK S01 817
pointings per face against 799 positions, +10.2 % search transmit time; scan_tx_vs_plan.py: x1.035 to x1.126 on two
small missions. The plan (time, energy, margins, verdict) is optimistic by that much and the engine and the plan
disagree beyond the user's +/-10 % (T6). Cause A (5-deg scan bins, +12 %) is already fixed (V6.53.3, ad5ddd6).

**Measurement before coding** (tools/rmpv2_fidelity/b1_lattice_count.py, positions_table replaced in memory, 9 test
missions x 2): done 8 December 2026 on the main PC, results in 7.1 below. The two earlier runs (night of 7-8 December,
killed for lack of memory; morning of 8 December, complete) were VOID: the replacement lived in the script's worker
only and the exact calculation's own process pools re-imported the analytic count, so most sectors were counted
analytically in both runs (0.0 % everywhere but the small missions). The script now sets RADAR_MAX_WORKERS=1.

**Decisions (the user, 8 December 2026).** Points 1-3 of "Where to code" below kept as written (lattice as
scanorder.sector_scan with the mean over N_SHIFTS, keep > 0.5, one lattice on the whole mask with the class of each
point's raster cell). Speed (cache or vectorised lattice): decided after the measurement (see 7.1, cost).

**Where to code.**
- radar/plan/optimizer.positions_table: per face k, the lattice points of so.lattice(sel & owner == k,
  *so.face_uv(sph, k), d, shift) for every shift in range(so.N_SHIFTS), d = spacing x HPBW_TX x lambda / D_env (the
  same d as scanorder.sector_scan), theta = asin(|(u, v)|), histogram per THETA_BIN_DEG, mean over the shifts. Keep
  the unscanned fraction as now (solid angle). scanorder imports optimizer: import scanorder lazily inside the
  function (or move lattice / face_uv into a small module both import).
- keep (sky blinding, fractional per raster cell): the lattice keeps a cell when keep > 0.5 (as the scan order
  does); the analytic count weighs by keep. Use the scan order's rule so that plan and engine agree.
- Surface classes (optimizer.py, then positions_table on m & (raster_cls == k); since B1 positions_by_class): do NOT build one lattice
  per class (edges counted twice; the measurement did, so its figures are slightly high near a body). Build the
  lattice once on the whole mask and give each point the class of the raster cell it falls in.
- Speed: so.lattice is a Python loop over rows; positions_table is called per frequency centre. Cache per (mask
  hash, f, spacing, keep hash) or vectorise the lattice if the measured cost is too high.

**After coding.**
1. MODEL_VERSION 6.53.3 -> 6.53.4 (header change log: tool only, RF model unchanged, positions counted on the real
   lattice); tests/testbench.REFERENCE_VERSION -> "V6.53.4" and python tests/freeze_reference.py (reference cases).
2. Check: tools/rmpv2_fidelity/scan_tx_vs_plan.py must give x1.00 (+/- 1 %) on every face; then, after the TEST_MOON_RV_ATTACK
   exact calculation is redone in RMP, engine_vs_plan_loads.py: search ratio about 1.0 (was 1.254).
3. A test in tests/test_physics.py: positions_table equals the scan order's pointings per 1-deg bin (mean of the
   shifts) on a small sector.
4. Ask the user before the N3 (rule), then refreeze with a tests/snapshots/JOURNAL.md entry (waveforms and verdict
   states that moved), Decision_journal entry, tracker row R1 g.

**Also pending, not B1.** The TEST_MOON_RV_ATTACK exact calculation kept in its work file predates V6.53.3: redo it in RMP
(about 45 min) before any RMPv2 run on it. numba on the scheduler / outcome for x100 (engine at x52): the user
chooses now or after R3. (Both since done: the exact calculation redone on 9 December 2026, B1-f row; numba, section 9.)

### 7.1 B1 measurement (8 December 2026, main PC, 9 test missions)

Analytic count (V6.53.3) -> real lattice (replacement in memory, one process per calculation). Test missions only:
these figures detect the size of the bias, they are not radar performance. Near a body the lattice was built once per
surface class (edges counted twice), so those sectors are slightly high (sky_demo, E_EARTH, frames HORIZON / ORBIT).

| Mission | Search time per sector (transmit fraction) | Verdict state changes |
|---|---|---|
| mission_example | S01 +3.1 %, S02 +3.2 %, S03 +5.1 % | none |
| mission_example.csv | S01 0.0 %, S02 +1.8 % | none |
| mission_veille500 | CONE_D1-D4 +9.3 %, VEILLE_KV +15.2 % (positions +17.2 %) | VEILLE_KV confirmation mode OK (KU1+7) -> NOK, P confirm gone (NOK 1 -> 2) |
| mission_redundancy_demo | 0 to +5.5 % (B3_EDGE +16.5 % on 1 position) | none |
| mission_synthetic_mix | FWD +15.8 %, KV +3.2 %, SHIPW +4.1 % | none |
| mission_sky_demo | SUN +4.6 %, EARTH +6.0 %, MOON 0.0 % | EARTH range ALERT (1261, load 0.8) -> NOK (886, 1.3) |
| mission_target_library | T_RV +0.7 %, T_RV_RETRO / T_DEBRIS / T_DECOY +4.9 %, T_SHIP +25.7 % | F1 energy OK 0.798 -> ALERT 0.800; F3 energy OK 0.800 -> ALERT 0.833; T_RV shed at the peak -> ALERT |
| mission_environment | E_EARTH +8.7 %, E_RV_SPJ +0.3 %, E_JAMMED +1.8 % | none |
| mission_frames | PROT +3.1 %, DEEP +1.2 %, ORBIT +20.0 %, HORIZON +29.3 %, AXIS +7.1 % | none |

Reading.
- Search transmit time goes up on every sector but a few unchanged ones: mostly +1 to +9 %, up to +15-29 % on
  small or off-axis sectors (VEILLE_KV, T_SHIP, ORBIT, HORIZON). The bias found on TEST_MOON_RV_ATTACK (+10.2 %) is general.
- The NUMBER of positions can go down while the time goes up (frames AXIS -21.5 % positions / +7.1 % time, PROT, DEEP,
  sky_demo SUN / EARTH, E_JAMMED): the lattice puts its points where the scan really goes, i.e. more off axis, where
  the pulses are longer. Positions alone are not the measure; time and energy are.
- Verdicts: 4 missions out of 9 change state (one OK -> NOK confirmation mode, one ALERT -> NOK range, two energy
  OK -> ALERT on faces at the 0.8 threshold, one shed at the peak). The analytic count is optimistic enough to hide
  real limits; B1 is needed.

Cost. Run times of the two passes are NOT comparable (analytic in the pools, lattice in one process). The lattice
count itself (positions_table, single process, sum over the run): 9 s (example.csv), 41 s (veille500), 72 s
(example), 159 s (frames), 173 s (synthetic_mix), 195 s (sky_demo), 405 s (redundancy_demo), 858 s (environment),
1303 s (target_library, 62 % of its 2089 s run). Too slow as is: the speed option (cache per mask / frequency /
spacing / keep, or a vectorised lattice) is needed; the user decides it with this table.

### 7.2 Coding B1 (decisions of the user, 8 December 2026, all as proposed) and tracker

Scope (the user, 8 December 2026, against T2 read strictly): B1 goes into the SHARED core and corrects RMP's exact
calculation too (a bias of the model, not a real-time addition, as fix A); RMP's verdicts move as measured in 7.1,
with the N3 and the refreeze.

Speed: a cache first (the vectorised lattice only if the cache gain is not enough).
- Key: the swept zone of one face (sector mask & scan zone & theta <= scan limit & keep > 0.5 & owner == face, and
  for the class count the raster classes inside it), as a hash of the mask bytes, with the raster's identity and the
  exact lattice step d (no rounding). Two calls with the same zone and step share the result, whatever the sector.
- Content: the count of the face per 1-deg scan bin (per class for the class count): a few hundred bytes. The
  unscanned fraction stays the solid-angle one, not cached.
- In memory, per process, LRU: tool.optimizer.lattice_cache_size = 4096 entries (~2 MB). No disk cache for now.
- Reuse counter and lattice build time: printed at the end of an exact calculation when RADAR_LATTICE_STATS=1
  (development only; main process only when the pools run).
- Class count (point 3): one lattice on the whole sector mask; each point takes the class of a raster cell of its
  occupancy square (the d/4 square of the lattice construction); points on cells of no class (unusable,
  clutter-blind) are not counted, as the analytic count left those cells out.
- face_overlap (step 5.3, information only) keeps its analytic count for now.
- Open (user 8 December 2026: align it, option a, a step B1-e to frame): the fast estimate (radar/estimate/cost_estimate.py,
  cost profiles) still counts w dOmega / cell; after B1 it reads lower than the exact calculation by the same bias
  (estimate-vs-exact, V6.45.0 -12 / +6 % per face). The failing instant-profile test of the N3 was NOT this gap
  (it read the snapshot frozen before B1).
- Pointings up to ~0.3 deg beyond the scan limit (lattice points of occupancy squares of cells still scanned):
  in the scan order since 4.3 bis, now counted by the plan too (last bin, evaluated at the limit). User 8 December
  2026: BRING THEM BACK TO THE LIMIT (step B1-f): such a pointing is moved radially onto the scan-limit circle in
  (u, v) (|(u, v)| = sin(limit)), in the shared lattice so that the scan order, the engine and the plan agree.

| Step | Content | State |
|---|---|---|
| B1-a | positions_table on the real lattice (scanorder.lattice, mean over N_SHIFTS), class count in one lattice, cache + counters, parameter lattice_cache_size | coded 8 Dec (optimizer.positions_table / positions_by_class / _face_lattice_counts, scanorder.lattice cells=True), not run yet (since run: N3 of B1-d) |
| B1-b | test in tests/test_physics.py: positions_table equals the scan order's pointings per 1-deg bin (mean of the shifts) on a small sector; cache hit gives the same table | done 8 Dec: test_plan_positions_are_the_scan_lattice_pointings (passed; also the class count, one and two classes) |
| B1-c | cache gain measured (RADAR_LATTICE_STATS, one short mission then mission_target_library, with the user's OK); vectorise only if needed | done 8 Dec, one process: mission_example.csv 74 calls, 73 % reused, lattice build 0.8 s (measurement 9.0 s); mission_target_library 972 calls, 78 % reused, build 5.6 s (measurement 1303 s), run 905 s (measurement 2089 s); positions, times and verdict counts identical to 7.1 on both. No vectorisation needed |
| B1-d | MODEL_VERSION 6.53.4 + change log, REFERENCE_VERSION, scan_tx_vs_plan.py x1.00 +/- 1 %, N3 and refreeze with the user's OK, JOURNAL / Decision_journal / tracker R1 g | done 8 Dec except scan_tx_vs_plan.py: N3 58.9 min, 406 passed, 5 failed (tests written for the analytic count, fixed; 4 needed a fix, 1 read the old snapshot), the 5 passed after the refreeze; snapshots refrozen (JOURNAL), reference cases V6.53.4 archived. LEFT: scan_tx_vs_plan.py and engine_vs_plan_loads.py once the TEST_MOON_RV_ATTACK exact calculation is redone in RMP (the user starts it); since done 9 Dec (B1-f row, C-3) |
| B1-e | the fast estimate (radar/estimate/cost_estimate.py, cost profiles) counts on the lattice (user: option a). Framed 8 Dec, all proposals kept by the user: three paths today, A raw analytic w dOmega / cell (BIASED, the target), B instant profile (_instant_rows, already rescaled per bin on the plan's positions, clip 1.5 kept), C recalibrated (exact / estimate ratios, invalidated by the version bump and measured again). Method: per face and 1-deg bin the cell weights of path A scaled by N_lattice / N_analytic (as _instant_rows does), N_lattice from optimizer._face_lattice_counts (the plan's code and cache). Decisions: (1) count on the exact calculation's raster (sphere_res_deg 0.2 deg; the 0.5-deg display grid is coarser than the d/4 occupancy squares and would undercount); (2) path A only; (3) track split between faces and the profiles' Pfa bucket (positions_bucket, x2 steps) stay analytic; (4) MEASURE the live cost first on TEST_MOON_VELOCITY_FRAME (live edit, background estimate), acceptance +0.5 s per instant at most; (5) MODEL_VERSION 6.53.7 (6.53.6 taken by the B1-f fix); (6) test raw estimate == positions_table on a small sector + exact vs estimate measured again on TEST_MOON_VELOCITY_FRAME t=0 (V6.45: -12 / +6 % per face); (7) coded AFTER the TEST_MOON_RV_ATTACK exact calculation and the scan_tx_vs_plan / engine_vs_plan_loads checks | **done** 9 Dec 2026 (B1 closed). Framed, decisions taken; RV checks done (B1-f-4). Decision 4 measured 9 Dec (tools/rmpv2_fidelity/b1e_live_cost.py, TEST_MOON_VELOCITY_FRAME, 5 instants): +2.8 to +3.5 s per instant (0.2-deg masks ~1 s, lattice cold ~2 s; warm 0.12 s; raster 0.7 s once per eps window) against a live estimate of 2-21 s with cached profiles and 64-181 s at the first visit, in the background worker: the +0.5 s acceptance NOT met. User 9 Dec, option a: ACCEPTED, criterion replaced by 'extra <= 15 % of the live estimate, computed off the window's thread' (b optimise first and c 0.5-deg display grid not kept). B1-e-1 CODED 9 Dec (V6.53.7, purpose / inputs / outputs agreed by the user): cost_estimate.lattice_scale (per owner face and 1-deg bin N_lattice / N_analytic, lattice points of a bin without grid cell given to the nearest bin of the face, cached with lattice_cache_size entries) applied to path A of allocation_demands and to estimate_sector_faces (positions, energy; track split kept analytic); test test_fast_estimate_positions_are_the_plan_lattice_count (passed, box across two faces and cap: positions per face equal positions_table). B1-e-2 DONE 9 Dec: cost table unchanged, impact 384 values all in the fast estimate (+1.3 to +5.8 % positions per mission), N3 59.3 min 414 passed (only the snapshot tests failed), refrozen, REFERENCE_VERSION V6.53.7 archived. B1-e-3 DONE 9 Dec (second machine; tools/exact_compare.py fixed: its resume-cache wrapper of optimizer._optimise_task lacked the prog argument): exact run V6.53.7 13.8 min, OK 116/116, energy 0.297 MW and S time 1.46 % per face. Window estimate (all 4 volumes priced by their instant profile, path B, not changed by B1-e): raw (NONE, no calibration) energy -8.4 to -0.3 %, S time -11.6 to +1.4 % per face; recalibrated -5.4 to +0.3 % / -7.5 to +1.4 %; per volume exact / estimate 0.99-1.07 (V6.45: -12 / +6 % per face; SP 1.00-1.10, S03 0.79-1.36). Path A alone (tools/rmpv2_fidelity/b1e_path_a.py, exact / estimate, analytic -> lattice): SP 2.99 -> 2.77, S01 0.91 -> 0.86, S02 0.85 -> 0.80, S03 3.36 -> 1.00: the count is now the plan's, the remaining gap of path A is its energy per position (cost profile of the volume against the plan), not B1-e. Was: exact vs estimate again on TEST_MOON_VELOCITY_FRAME t=0 (tools/exact_compare.py then tools/estimate_compare.py; V6.45: -12 / +6 % per face); Decision_journal |
| B1-f | pointings beyond the scan limit brought back to the limit (user 8 Dec): radial projection onto |(u, v)| = sin(limit) in scanorder.lattice (scan order, engine and plan together), then N3 and refreeze with the user's OK. Decisions (user 8 Dec, recommendations kept): (1) every projected point kept, no merge of close neighbours (count unchanged, time prudent); (2) r_max a REQUIRED argument of lattice() (no caller can forget it; it enters the lattice cache key); (3) MODEL_VERSION 6.53.5 (tool only, RF model unchanged); (4) order: B1-f, then the TEST_MOON_RV_ATTACK exact calculation redone in RMP (user), scan_tx_vs_plan / engine_vs_plan_loads, then B1-e | done 8 Dec: B1-f-1 coded and pushed (60851b6); B1-f-2: N3 46.0 min (411 passed, 1 order-dependent test fixed), 252 values changed (max -0.23 %, no verdict change), refrozen, reference cases V6.53.5 archived. TEST_MOON_RV_ATTACK exact calculation redone (8 Dec 21:25): NOK, a tool fault: the points on the limit sat in the bin [75, 76), which made a 75-80 deg report group judged at 76 deg, beyond the Ku limit (0.7 % of S01 out of Ku reach, no confirmation mode P2, 9 track brackets P3). B1-f-3 (V6.53.6, user: option b): a pointing on the limit falls in the last bin inside the cone (scanorder.pointing_bins), test test_no_scan_bin_beyond_the_scan_limit; coded, 6 tests passed, pushed c816d73; N3 (55.6 min) 413 passed, 0 failed outside the snapshots, 1314 values changed, VEILLE_KV confirmation None -> KU1+7 (the B1 NOK was this artifact), refrozen, reference cases V6.53.6 archived; TEST_MOON_RV_ATTACK exact calculation redone headless after it (9 Dec 00:31, 38.7 min): verdict OK 128 / 128. Checks: engine_vs_plan_loads search x1.000 on the 4 faces (was 1.254; 770 pointings / 770.3 plan positions), confirmation 0.96-1.07 (draws); calibration S and Ku x1.500 in the engine (outside B1, to look at); scan_tx_vs_plan x0.984-1.040 on shift 0 alone, x1.0000 on the mean of the 3 frame shifts (one frame +/-6 %, the lattice dither). B1 (V6.53.4) had the same fault for its points beyond the limit: the mission_veille500 VEILLE_KV confirmation NOK of the B1 refreeze is likely this artifact (check after the N3) |

## 8. Engine calibration phase (decisions of the user, 9 December 2026)

Finding: the "engine calibration x1.5" left open by B1-f-4 is an artefact of the measurement window.
`tools/rmpv2_fidelity/engine_vs_plan_loads.py` measured 200 s of TEST_MOON_RV_ATTACK; the online scheduler releases the first
calibration of every face and band at t = 0, then one every `cal_interval_s` (300 s): one calibration per 200 s
against the plan's one per 300 s, x1.5 exactly (S 0.01 s, Ku 0.05 s). Over a long session the ratio tends to 1. A real
point of the model remains: the four faces calibrate together at t = 0, deaf at the same time.

| # | Point | Decision |
|---|---|---|
| Q1 | measurement window | the diagnostic measures a whole number of calibration intervals (600 s) and compares the calibration by count as well as by time share |
| Q2 | phase of the calibrations | fixed stagger per face and band: face k released first at k x `cal_phase_face_frac` x interval, Ku offset from S by `cal_phase_ku_frac` x interval (0.25 and 0.125: no two faces deaf together, reproducible, no burst at the start) |
| Q3 | where | **the RMPv2 engine only** (`radar/loop/schedule.py`). Not in RMP's offline scheduler (`scheduler._timeline`, `montecarlo`): those build one window per face and band (horizon up to the longest revisit, often below 300 s) with one calibration at t = 0 on purpose, to measure its delay (P0), the faces independent; a phased calibration would often fall outside the window and the stagger has no effect there. RMP unchanged (T2): no MODEL_VERSION, no snapshot change. The test "online = offline rule" keeps a zero phase |
| Q4 | `scan_tx_vs_plan.py` | averaged over the N_SHIFTS frame shifts, as `positions_table` |
| Q5 | TEST_MOON_RV_ATTACK check | on the main PC (the plan rebuild crashed here on 9 Dec with BrokenProcessPool during the tracking budget, as on 12 Nov; cause not verified) |

| Step | Content | State |
|---|---|---|
| C-1 | this section, decision journal | done 9 Dec |
| C-2 | `[tool.loop] cal_phase_face_frac` 0.25 and `cal_phase_ku_frac` 0.125 in `radar_system.toml`; `OnlineScheduler` releases the calibration of face k and band b at its phase (argument, the toml values by default, 0 in the offline-equality test); test: calibrations staggered per face and band, exactly N per N intervals (run with the user's OK) | **done** 9 Dec: `radar/loop/schedule.py` (`cal_phase_frac`, `OnlineScheduler(cal_phase=...)`), test `test_online_calibrations_staggered_per_face_and_band` (`tests/test_loop.py` 15 passed) |
| C-3 | `engine_vs_plan_loads.py` over 600 s with the calibration count; `scan_tx_vs_plan.py` on the mean of the shifts | **done** 9 Dec: scan_tx_vs_plan x1.0000 on the 4 faces of the 2 missions (mean of the 3 shifts; per shift x0.94 to x1.04), pointings equal to the plan's positions |
| C-4 | TEST_MOON_RV_ATTACK: engine / plan calibration x1.00 on the main PC (the user's OK) | **done** 9 Dec 2026 (main PC, `engine_vs_plan_loads.py 600`, 25 s): calibration S and Ku x1.000 on the 4 faces, count 2 / 2 expected everywhere; search S01 x1.000 (770 pointings / 770.3 plan positions per face); confirmation S01 0.972 / 0.998 / 1.033 / 0.996 (draws). No tracking class with rho > 0 in the TEST_MOON_RV_ATTACK plan: tracking engine / plan still to compare (another scenario or R6). The x1.5 is closed |

## 9. R1 g, numba toward x100 (decisions of the user, 9 December 2026, all as recommended; work in autonomy)

Starting point (7 Dec, TEST_MOON_RV_ATTACK, 100 s, 163 271 looks, 520 detections): x52, 1.9 s per 100 s (scheduler 1.28 s,
oracle 0.60 s, outcome 0.34 s). Much of it is the Python objects (one `Event` per task, one `Look` per pointing) and
the draws one by one; numba pays only with the data in arrays.

| # | Point | Decision |
|---|---|---|
| N1 | scope | an **array pipeline**: the scheduler gives arrays of looks; the look geometry and the outcome in arrays; the oracle's pre-filter on arrays; objects only for the candidate looks, the echoes, the detections and the journal. The oracle compiled only if the measure asks for it |
| N2 | draws | new draw streams allowed (same laws, reproducible with the seed, not identical draw by draw to the Python engine), checked by statistical equivalence. Where it costs nothing the fast path keeps the very draws of the Python engine (scheduler: block draws of the same generators, identical) |
| N3 | Python engine | **kept** as the reference (`Engine(..., fast=False)`), used by the tests |
| N4 | acceptance | x100 required, **x150 aimed** on TEST_MOON_RV_ATTACK (headroom for R2 / R3) |
| N5 | journal | played mode: no `Look` object (arrays only, detections as objects); headless mode: every look written as today (materialised for the journal) |
| N6 | where | coded on the second machine, **measured on the main PC** (RV plan cache) |
| N7 | compilation | numba `cache=True` (10 to 30 s at the first session), the tests' own numba caches |

Design (fast path, `radar/loop/fastsched.py`, `radar/loop/fastengine.py`):
- **scheduler kernel** (numba): the same rule as `radar/loop/schedule.py` (`_advance_band`: common slots, greedy priority
  then deadline, recharge pauses, harmonic Ku lanes outside the S slots, B3 alignment) on flattened arrays: sources
  (kind, priorities, period, service, next release, frame and dwell counters), the frames of the scan order (dwell
  durations, pointings), a binary heap per lane, the slots per band; the Poisson sources (E1 reserved load) read
  block draws of their own numpy generator (the same values as one at a time); the kernel returns at a clean point
  when a buffer must grow or be refilled. Identical events to the Python scheduler (test);
- **looks**: the geometry of every pointing of the scan order computed once (direction, frequency, plan reference,
  beam width); a search event's looks are a slice of them; look ids in emission order as the Python scheduler;
- **oracle**: `Oracle.candidates(ts, dirs, hpbw)` (the same pre-filter on arrays); `Look` objects only for the
  candidates, answered by the exact `look()` in the same order (identical echoes and RCS draws);
- **outcome**: the false alarms drawn per look in one batch (their own generator), the echoes judged one by one as
  today (their own generator); eclipse by `searchsorted` on the slot arrays.

| Step | Content | State |
|---|---|---|
| g-0 | profile of today's code on the main PC (`engine_profile.py`) | second machine 9 Dec 2026: Python engine x26 under the profiler on 20 s of TEST_MOON_RV_ATTACK (1541 looks/s, 24 us per look), the scheduler about two thirds of the time; main PC: to do |
| g-1 | this section; the fast scheduler kernel and its flattened state; test: identical events and looks to `OnlineScheduler` on a plan (several seeds, steps) | done 9 Dec 2026: `radar/loop/fastsched.py` (numba kernel per band, a binary heap per lane, Poisson gaps drawn in blocks from each source's generator: the same values); identical events, looks, slots and pauses (`test_fast_scheduler_equals_the_online_scheduler`, also overloaded faces with 2172 pauses from 64-place heaps); the buffers sized at each slot by a bound of the releases before its end (numba checks no bounds: a heap overflow found and fixed this way) |
| g-2 | `FastEngine`: looks as arrays, oracle candidates on arrays, batch outcome; tests: played = headless, statistical equivalence with the Python engine (detections and false alarms per look within 3 sigma over several seeds) | done 9 Dec 2026: `radar/loop/fastengine.py`; `Oracle.candidates(ts, dirs, hpbw)` (the pre-filter of `look_many` on arrays), `RadarInputs.oracle_candidates`, INTERFACE_VERSION 4; echoes judged as `Outcome.look` (same generator: without false alarms looks, echoes and detections identical to the Python engine), false alarms: count from [seed, 6404], values from [seed, 6405]; tests `test_fast_engine_equals_the_python_engine` (identity without false alarms, played = headless with them, the pre-filter), `test_fast_engine_draws_statistically_equal` (6 seeds, 3 sigma) |
| g-3 | `sim.radar_run` and the tools on the fast engine (`--python` keeps the reference); speed measured on a small plan here | done 9 Dec 2026: `sim.radar_run` on the fast engine (journal meta `engine`), `--python` the reference; `tools/rmpv2_fidelity/fast_engine_speed.py`; the other fidelity tools stay on the Python engine (they read its objects). Synthetic 4-face plan here (74 800 looks per 60 s, a sparse oracle): Python x195, fast headless x685, fast played 0.05 s x354: the oracle and outcome are not in these figures (the real scene decides g-4) |
| g-4 | measure on TEST_MOON_RV_ATTACK on the main PC: x100 required, x150 aimed; else g-5 the oracle compiled | second machine 9 Dec 2026, 300 s of TEST_MOON_RV_ATTACK (`fast_engine_speed.py`, one oracle per run): Python headless x60, fast headless x143, fast played (0.05 s) x95 (x88 before the scheduler was advanced by 0.5 s blocks, `fastengine.SCHED_CHUNK_S`; 0.1 s since gap E, 10 December 2026, `tool.loop.sched_chunk_s`); 462 203 looks and 3241 echoes for all, fast played = headless (124 echo detections, 1494 false alarms); played limited by the oracle (pre-filter 42 %, of it the ship attitude per look; exact looks 30 %), the scheduler 6 %. **Main PC 9 Dec 2026** (plan cache reused): Python headless x67.3 (4.46 s), fast headless **x161.8** (1.85 s), fast played **x113.1** (2.65 s): x100 required MET, x150 aimed not met in played mode; 462 203 looks and 3241 echoes for all, fast played = headless (124 detections, 1494 false alarms; Python 126 / 1399, other draws, N2). **g-5 decided by the user 9 Dec 2026: not now**, looked at again at the MVP (R5-min) if needed (options then: the pre-filter alone, about x150-170 estimated, or the whole oracle) |

## 10. R5-min, the MVP: framing (decisions of the user, 9 December 2026, all as proposed)

Goal: play TEST_MOON_RV_ATTACK in a window in real time up to x100 and see what the radar detects beside Truth. Base: the 3D
view and clock of the Scenario Editor (`ui/common/sim_view.py`) and the fast engine in played mode (`radar/loop/fastengine.py`,
x113 played on the main PC).

| # | Point | Decision [D] |
|---|---|---|
| M1 | where | ~~no new window: a Radar layer in the Scenario Editor~~ **changed 10 December 2026 (user): a dedicated application, the Radar Mission Player** (`radar_player.py`, `ui/gui/player_window.py`, launcher `Radar Mission Player.bat`): it opens a work file prepared in the Scenario Editor then computed in the mission preparation and plays it from the radar's point of view (the editor prepares, it does not play; its radar switch removed). Same core (the editor's 3D view `ui/common/sim_view.py`, nothing editable, and `ui/common/radar_layer.py`); Truth shown = the flight plan's run the radar's oracle answers from (not the editor's preview); ship view at start; refused with the reason without a scenario, without an exact calculation kept at `t_nav`, with a cancelled one or a mission changed since; a verdict other than OK asked (play anyway?). **V2: the three tools brought together and harmonised in one application** (status 14 December 2026: that application, the Radar Suite, was dropped by the user on 13 December 2026, the three applications stay; the launcher is also started by `Radar Mission Player.exe` at the repository root; since 11 December 2026 the Player no longer needs an exact calculation kept at `t_nav`: `sim/document.playable` refuses only a file without a scenario or whose mission does not read, and asks before playing mission plans whose worst verdict is not OK) |
| M2 | plan | the Pmiss plan at `t_nav` of the work file, fixed (A2); without an exact result in the file, a message "compute the mission in RMP first" (status 14 December 2026: replaced by the mission plans and RULES LIGHT online, 11 December 2026, then the real-time model by default, 13 December 2026; see M15) |
| M3 | engine | fast engine, played mode, one advance per frame (`tool.display.sim_fps`), fixed seed (C7), in a worker thread (the display never frozen; since 12 December 2026 in a process of its own, `ui/common/radar_process.py`) |
| M4 | clock | the existing controls; with the radar layer the speeds capped at x100; pace not held: the clock slows down and shows it (T4), badge "x asked / x achieved", orange below 90 % |
| M5 | views | a 3-position selector: **Truth** (as today), **Radar** (the detections only, objects hidden), **Both** |
| M6 | detections | one dot per detection at the direction and range the engine measures, coloured by face; true targets and false alarms alike (the radar cannot tell them), no link to Truth in the MVP; persistence 5 s of scenario time, fading |
| M7 | resources | minimal: per face, looks / s, detections / s, false alarms / s; the full gauges with R5 |
| M8 | seek | a move of the slider restarts the engine at the instant picked with an empty state (no tracks in R5-min) |
| M9 | out of the MVP | engine confirmation and tracking (R3), plan by instant (R2 / R4), session log (R6), the domain-of-interest tracks in the engine |
| M10 | checks | a headless test of the clock -> engine adapter (advance, slow-down, restart), x achieved measured in the window (R5m-e, g-5 decided again if x100 is not held), the user's on-screen check |

Order (user, 9 December 2026, as recommended): DI-4h, then R1 h, then the sincerisation pass SINC, then R5-min coded.

Variables settled before coding (user, 10 December 2026):

| # | Point | Decision |
|---|---|---|
| M11 | colour of a detection | the colour of the classification it is associated with, `pending` by default until the CMS or the operator applies one (`[tool.display.identity_colors]`, pending #FFFF00); in R5-min no association (no tracks): every detection pending |
| M12 | size and fading | 6 px, opacity falling linearly over the 5 s of scenario time of M6 |
| M13 | speeds with the radar layer | x1, x10, x30, x50, x100 (x0.1 added by the user on 12 December 2026, `tool.loop.play_speeds`) |
| M14 | plan cache | missing or stale: rebuilt in the background at the radar layer's activation, with a progress bar (about the time of the exact calculation, 12 min on TEST_MOON_RV_ATTACK); the plan's signature covers today the whole scenario (threats included): narrowing it to what the plan reads (the mission's volumes, the ship's navigation and the sky at `t_nav`) is a separate step AFTER the MVP, once checked what the exact calculation reads of the scenario (decisions I1 / I7 touched) (status 14 December 2026: no plan cache is rebuilt by the Player since 11 December 2026: it plays the mission plans computed in the mission preparation, RULES LIGHT online or the real-time model) |
| M15 | A2 fixed plan | **blocking for combat, corrected RIGHT AFTER R5-min** (user, 10 December 2026: "R5-min reached, then corrected"; was "V2", the post-MVP version now called V7, the same day): the plan fixed at `t_nav` drifts when the ship's attitude or the sky change (in combat the attitude changes all the time, the sky fast when the orbit is altered). Two drifts: (1) the WORLD's physics: the look tables carry the sky noise the plan expected, not that of the direction actually aimed at t (a Sun or Earth entering a beam unseen): a simulation error, to correct first (sky noise per look at its real direction); (2) the RADAR's plan: pointings fixed in the ship frame of `t_nav` (E2), waveforms and energy of the former sky: a realistic behaviour once the radar re-plans itself, to frame with the user (a: pointings re-projected each frame, waveform of the face's scan angle; b: background re-planning by the fast estimate every N s or on an attitude / sky change; c: a library of plans, not recommended). R5-min shows the drift (attitude since `t_nav`, real sky noise against the plan's). Status 14 December 2026: corrected by the re-planning in the play (rule-based planner P6, 10 December 2026; attitude trigger, gap A4), the pointings turned at transmit time (gap A1, `radar/loop/pointing.py`), the mission plans (11 December 2026) and the real-time model with its live sky (RT-1 to RT-6b, `Realtime_pointing_model.md`) |

Presentation in the Radar Mission Player (user, 10 December 2026, all as recommended):

| # | Point | Decision |
|---|---|---|
| M16 | view selector (M5) | three buttons **Truth / Radar / Both** in the playback bar, beside the pace badge; **Both** at opening; Radar hides the objects (markers, labels, paths), keeps the bodies, the sky and the mission volumes; since 14 December 2026 a fourth button **TAC DISP** (tactical display, mode `tactical`): the radar's tracks with their tactical symbols (adopted identity, CMS class from `tool.display.tactical_class_min_prob`), no object, plot, false alarm or beam (game_ui/Rationalised_UI_spec.md 13.3); **since 14 December 2026 (VIEW-TOGGLES)** three independent keys TRUTH / RADAR DATA / TAC DISP (Both removed, any combination but none, TAC DISP alone at start in the Player, `tool.display.view_*_on`); the plots, datablocks and false alarms per their own keys in TAC DISP too (TACDISP-PLOTS, start states `tool.display.radar_*`); right-click on a track in TAC DISP: the operator's manual classification (MANUAL-ID, recorded in the play's operator file and replayed headless, `radar/loop/operator.py`) and manual characterisation (MANUAL-CHAR, submenu "Characterisation": the class at 1.0 in place of the CMS's probabilities, the same record and replay; operator file version 2, radar journal version 8); the 3D views' options common to the three projections (VIEW-COMMON) |
| M17 | per-face counters (M7) | a small table over the 3D view, top left: 4 faces x looks / s, detections / s, false alarms / s (window 1 s, `radar/loop/player.RATE_WINDOW_S`) |
| M18 | drift of the fixed plan (M15) | a line under the counters: the attitude turned since `t_nav` (deg) and, per face, the real sky noise against the plan's (dB); orange beyond `tool.loop.drift_att_alert_deg` = 1 deg and `tool.loop.drift_sky_alert_db` = 0.5 dB |
| M19 | sky gap measured on | per face, up to 64 distinct pointings looked at over the last second of play (`radar/loop/player.RECENT_LOOKS_MAX`), the signed gap of largest size (a Sun entering one beam seen at once); T_sys with the sky of `t_nav` (`truth.engine.sky_at`, the plan's) and the sky at t, same ship-frame directions, bodies + galaxy + stand-off jammers + structure (`truth/radar_drift.py`, a thread of its own, about once a second of wall time) |
| M20 | search beams drawn (user, 10 December 2026) | the beams the arrays really transmit, in the Radar Mission Player: **search only** (the confirmations, initiations and track updates have no direction before R3, E1; purple confirmation and red tracking kept for then); each a truncated cone from its **real aperture** (the face's TRSA octagon, or the sub-aperture of a partition dwell, the look's rank in the dwell giving which part: a display convention) at its **real -3 dB TX beamwidth** along u and v (the scan broadening in the scan plane only) to the **farthest asked range of the volumes the look serves** (user, 10 December 2026, option B: its own volume's, and that of a volume its volume relieves where the pointing falls in the relieved cells of the plan's `relief`; TEST_MOON_RV_ATTACK: S02 RELIEVED by S01, no search of its own, so S01's beams toward S02 reach 3000 km, elsewhere 500 km) (`radar/loop/beams.py`); shown for its **real dwell**, a dwell shorter than a frame shown in one frame (paused: the looks transmitting at the instant); blue `tool.loop.beam_color` #1E90FF, constant opacity `beam_opacity` 0.15, far-end outline `beam_outline_opacity` 0.5 (Claude's proposal, to confirm), `beam_sides` 16, no cap (`beam_max_per_frame` 0, measured at R5m-e; since 12 December 2026 300 per frame, b0905a8); same rules as the detections (ship view, Radar and Both), a **Beams** button in the playback bar, on at start |

Sub-steps proposed: R5m-b1 clock -> engine adapter (`radar/loop/player.py`, no GUI, headless test), R5m-b2 the clock
(speeds, slow-down badge; first as a switch of the editor, moved the same day into the Radar Mission Player, M1),
R5m-c the view selector and R5m-d the detections, the per-face counters and the drift (both coded 10 December 2026, not run yet; since tested, R5m-f), R5m-e the launcher (`Radar Mission
Player.bat`, done with R5m-b2) and the speed measured in the window.
