# Migration to a fast software architecture (real-time exact calculation)

12 November 2026

**SUPERSEDED (user, 14 December 2026): kept as history only.** Status (14 December 2026): phase 0 (profiling) was done on 5-6 December 2026 (sections below). The aim of an exact
calculation in real time was then left by the user's decision of 10 December 2026: a rule-based planner, the exact
kept as an offline benchmark (`Rule_planner_specification.md`), and since 13 December the real-time pointing model
(`Realtime_pointing_model.md`). Phases 1-6 and the questions below are not being pursued as written.

## Context and aim

Aim: run the exact calculation of the tool (optimiser, allocation rule, relief, verdict) in real time, that is one plan
in ≤ 1 s on an event and 60 plans per second of manoeuvre, against 56 to 540 s per instant today. The gain sought is
about ×10⁴, without changing a single result.

The real system will have to plan its resources with the exact model, not with the fast estimate: on
`TEST_MOON_VELOCITY_FRAME` the estimate says OK where the exact calculation says NOK (memory bandwidth at 119–149 %). The same
code must serve the mission preparation on the ground and on board.

**In scope:** the exact calculation of one instant (`radar/plan/optimizer.py`, `radar/plan/allocation.py`, `radar/plan/redundancy.py`,
`radar/plan/margin.py`, `radar/plan/validation.py`, `radar/track/tracking.py`, `radar/rf/radar_model.py` and their dependencies) and its
repetition over a series of instants (`radar/estimate/time_profile.py`).

**Out of scope:** the on-board signal processing (beamforming, banks, CFAR, about 5·10¹⁸ op/s per face), which belongs
to the hardware of 2050; the Monte-Carlo verification, which stays outside the real-time loop; the graphical interface
and the scenario simulator, already largely compiled.

## Present state

The exact calculation of one instant takes 56 to 540 s on 8 processes (non-regression cases of the N3), that is 1.5 to
9 min according to `performance-risks.md` (`Working_notes/performance-risks.md`). No detailed profile exists: it is
not known where that time goes (12 November 2026; phase 0 below has measured it since).

| Element | Today | Consequence for the speed |
| --- | --- | --- |
| Language of the exact calculation | pure Python for the optimiser, the allocation, the tracking, the relief; NumPy for the rasters | interpreted loops and function calls, a cost per call of the order of a microsecond |
| Compiled code | Numba only in `radar/rf/sky.py`, `truth/fast.py`, `truth/propagate.py` and one kernel of `radar/rf/radar_model.py` | most of the exact calculation does not benefit from it |
| Parallelism | `ProcessPoolExecutor` in `radar/plan/optimizer.py`, half the cores by default | data copied between processes, one cache per process |
| Caches | memoisation of `solve()` and `solve_base()` per process (≈ 50 MB), masks, sky, `antenna_cache.json`, `cost_table.json`, `.calibration_cache.json` (now `cache/radar/estimate/calibration_cache.json`) | lost at every start of the tool, warmed up again at every calculation |
| Mission data | Python dictionaries (`sec: dict`) passed everywhere | slow access by key, no contiguous memory layout |
| Sequence | the whole instant is recomputed, up to 4 re-plannings per degraded volume (secant) | no reuse of the previous plan, an incompressible sequential part |
| Reference | frozen values at rel 1e-9 (`tests/snapshots/`, 3 606 values in the last freeze), `JOURNAL.md` | a non-regression base already in place |

Hot spots assumed, to confirm by profiling: the evaluation of the candidates of the optimiser (waveforms × frequencies ×
lattice spacings × scan bins), the rasters of the volumes and of the sky, and the re-plannings of the allocation rule.

## Phase 0: profile measured (5 December 2026)

Main PC (AMD Ryzen 7 9800X3D, 8 cores / 16 threads, AVX-512, 64 GB), model V6.53.2, py-spy at 100 Hz in every process
(`py-spy record --subprocesses`). Self time is where the CPU was when sampled: NumPy's C code is charged to the Python
function that calls it, and the Numba kernels to their Python name.

| Run | Wall time | CPU time | Where the time goes |
| --- | --- | --- | --- |
| A. Time profile of `TEST_MOON_VELOCITY_FRAME`, first 3 of its 335 instants (fast estimate + relief) | 345, 310, 283 s per instant | 29 CPU-min (≈ 1.9 cores busy) | surface clutter of the Moon 50 % (`environment.clutter_over_signal`: bilinear lookup `look` 31 %, sub-aperture and profile gains 8 %), sky noise sums 29 % (`sky._near_sum`, `_disk_sum`, **already Numba**), the relief's own plans 23 % inclusive |
| B. Exact calculation of `TEST_MOON_VELOCITY_FRAME` at its `t_nav` (8 workers, resume cache off) | **11.7 min** (39–52 min measured on V6.44, 13 November) | 49 CPU-min (≈ 4.2 of 8 workers busy) | Ku confirmation and tracking budget 82 % inclusive (`tracking._ku_freq_task`): `detected_snr_quantiles` 20 %, `_interp_grid` 16 %, `pd_single` 8 %, `_tx_gain` 4 %; sky sums 17 % (Numba) |
| C. N3 case `mission_redundancy_demo` (case cache off) | 15 min | 83 CPU-min | Ku budget 92 % inclusive: `_interp_grid` 27 %, `detected_snr_quantiles` 27 %, `pd_single` 15 %, `_tx_gain` 6 % (inside `ConfirmStats.s2_vec`, 49 %, called by the bisection of `s2_min_margins`) |

Findings:
- The time is in a few dense numerical kernels, not spread over interpreted Python: the clutter of a surface
  (directions × ring points), the Gauss-Hermite confirmation statistics of `s2_vec` ((M, n, 12, 12) arrays, eight
  cluster beams, one `pd_single` per beam, at every step of a bisection) and the sky sums. NumPy runs them with many
  temporaries of the full size: memory-bound, a fused compiled kernel would run them in one pass.
- `detected_snr_quantiles` integrates a Gamma law on 40 001 points at every call, cached by the exact value of the mean
  SNR (256 entries), so it is recomputed for almost every margin. Its result scales exactly with the mean SNR
  (x = snr_mean × grid, y = k × grid): computed once per fluctuation and multiplied, the same values to rounding.
- The sky sums are already compiled: only reuse (between instants, between plans) can reduce them.
- The exact calculation keeps about half of its 8 workers busy (sequential passes, fewer tasks than workers).

Consequence for the levers: **algorithm first** (the quantile scaling, about 20 to 30 % of B and C at no cost; reuse of
the relief plans and of the sky between instants for A), **then Numba** on the clutter and `s2_vec` kernels (fused,
parallel, the AVX-512 of the machine used by LLVM). Rust brings nothing on these kernels that Numba does not, and the
interpreted orchestration is small; a GPU would need FP32 to beat the CPU (FP64 at 1/64 on the RTX 4080), so a relaxed
tolerance and a refreeze. Estimated gains (Amdahl, to confirm by measure): A ×1.8 with the clutter compiled, more with
the reuse of the sky and relief; B ×2; C ×4 to ×5.

### Phase 0: first results (5 December 2026)

Done, each with the numpy path kept (switch `use_numba`) and a test of equality of the two paths:
1. `detected_snr_quantiles` scaled from one unit curve per fluctuation: 0.39 ms → 1 µs a call, equal to 8e-15.
2. Numba kernel of `ConfirmStats.s2_vec` (`[tool.confirmation] use_numba`): Ku pass ×20 to ×24, equal to 1.3e-15.
3. Numba kernel of `ConfirmStats.ku()` (KU1+7 / KU7): ×10 to ×12; the KU7 failure is now averaged directly in both
   paths (it was 1 − success, ill-conditioned: 1e-16 rounding raised to 1 / attempts gave 5e-7), equal to 2.1e-15.
4. Numba kernel of the surface clutter `clutter_over_signal` (`[tool.environment] use_numba`): ×50 to ×140, equal to
   2.8e-12 over 384 configurations.

Measured: case C 15.1 → **7.7 min** (0 value differs from the snapshot); case A, cold caches: 345 → 315 s an instant
only (the clutter falls to 0.6 % but the sky sums, already compiled, take 37 % and the estimate keeps 2 to 3 processes
busy; 180 s with the on-disk profile caches warm); B not measured again. Occupancy of C (py-spy timeline, idle samples
kept): 6.5 to 8 of 8 workers busy until the last 70 s, where 3 long Ku budgets finish alone (lever left aside by the
user: at most 10 %). Next levers for A: reuse of the sky and of the relief plans between instants (revisits the
decision of 30 November), parallelism of the estimate.

6 December 2026 (user): the plans of one instant side by side. The relief plans of its volumes, and the cost and
instant profiles of the estimate (found by a dry pass, `cost_profile.collect_requests`), run in threads sharing the
8-process pool (`optimizer.side_by_side`; the process caches under a lock); results identical to the bit
(`test_plans_side_by_side_equal_the_loop`). Instant t = 0 of TEST_MOON_VELOCITY_FRAME: 180 → 127-140 s warm,
315 → 246-252 s cold. The
machine is then nearly saturated (the sky sums already use the 16 Numba threads of every process; 2 threads instead:
187 s). A process cache of the ranges per (centre, spacing), to share them between the instant profile and the relief
plan of a volume, was tried and dropped: they share one evaluation in twelve (the instant profile at the table's
centre, the relief at four quiet centres, then every spacing at its best). Time of a cold instant: profiles ≈ 125 s
(slowest volume), relief plans ≈ 122 s; warm: the relief plans only. What remains is computing less: reuse of the sky
and of the relief plans between instants (the decision of 30 November).

## Target requirements

The hard requirement is the throughput during a manoeuvre: 60 exact plans per second when the ship turns at 30°/s,
since the volumes are rebuilt every 0.5°. The latency, on the other hand, is relaxed by planning ahead on the commanded
attitude.

| Requirement | Value proposed | Origin |
| --- | --- | --- |
| Plan on an event (new target, jamming, failure, navigation deviation) | ≤ 1 s | proposal, to validate |
| Throughput during a manoeuvre | 60 plans/s at 30°/s | `repointing.rate_max_dps` 30°/s, rebuild threshold 0.5° (pass G1) |
| Lead of the planning ahead | ≥ 1 s on the commanded attitude | proposal |
| Mission profile (`radar/estimate/time_profile.py`) | the whole flight plan in exact calculation in < 1 min | proposal; today at most 8 instants go to the exact calculation |
| Fidelity | results identical at rel 1e-9 to the frozen values, on every test mission | present rule of the snapshots |
| Determinism | same input, same plan, whatever the number of cores | required for certification and to compare ground and board |
| Source of the values | `radar_system.toml` remains the single source | rule of the global parameter file |
| Reference machine | present dual-processor server, 64–128 cores, optional GPU | to show the feasibility today; the on-board target of 2050 is separate |

The "proposal" values are for you to decide (rule "ask for every variable").

## Target software architecture

The exact calculation becomes a permanent service, called by every tool, that rests on a compiled kernel and on caches
kept in memory. The present Python code remains the non-regression reference.

&#91;embedded content: target software architecture · service, kernel, reference\]

The input state goes through the incremental recalculation and the planning ahead before it reaches the thread pool,
which calls the kernel; `radar_system.toml` feeds the whole service.

- **Compiled kernel**: `solve_base`, `solve_look`, `detection.required_snr_db`, position losses, rasters of the volumes
  and of the sky. Inputs as contiguous arrays, without dictionaries.
- **Thread pool**: a single process with shared memory and caches, instead of `ProcessPoolExecutor` and one cache per
  process.
- **Incremental recalculation**: each volume carries the key of its inputs (geometry, sky, target, resources); only
  the volumes whose key changes are planned again, and the allocation rule starts from the previous plan.
- **Planning ahead**: a queue of future plans computed along the commanded attitude (flight plan, manoeuvre nodes); a
  navigation deviation or an event triggers a recalculation.
- **Interfaces**: the same API serves the mission-preparation tool, the mission profile and, later, the on-board
  scheduler.

## Levers of gain and estimate

The combined gain is estimated between ×10³ and ×3·10⁴, that is a plan in 5 ms to 0.5 s instead of 56 to 540 s. These
factors are generic orders of magnitude, not measured on this code: phase 0 replaces them by figures.

| Lever | Estimated gain | Condition | Limit |
| --- | --- | --- | --- |
| Compiled kernel (radar equation, losses, required SNR, rasters) | ×20–100 | Python loops replaced by native code, data in contiguous arrays | lower gain where NumPy already vectorises |
| Persistent caches in memory | ×1–3 | a service that lives between two calculations, caches shared between threads | memory: ≈ 50 MB per process today, to bound |
| Incremental recalculation | ×3–10 | redo only the volumes whose input changed; start from the previous plan | a turn touches every volume not tied to the ship |
| Parallelism (8 → 64–128 cores, threads) | ×5–10 | candidates, frequencies and volumes evaluated in parallel, without copies between processes | sequential parts: allocation, up to 4 re-plannings |
| Planning ahead | does not reduce the calculation, changes the requirement | plans computed in advance on the commanded attitude | does not cover the unforeseen (target, failure): the ≤ 1 s remains |

The formula of the gain, with t₀ the present time and gᵢ the gains:

```latex
t_{\text{plan}} = \frac{t_0}{g_{\text{compiled}} \, g_{\text{caches}} \, g_{\text{incremental}} \, g_{\text{parallel}}}, \qquad t_0 = 56\text{ to }540\text{ s}
```

During a manoeuvre, 60 plans/s with plans of 50–500 ms need 3 to 30 planners in parallel, that is one or a few servers.

## Migration plan in phases

Seven phases, each delivered by a commit and validated on the frozen values before the next one. Only what phase 0
designates as costly is compiled.

| Phase | Content | Deliverable | Exit criterion |
| --- | --- | --- | --- |
| 0. Profiling | profile the N3 cases and `TEST_MOON_VELOCITY_FRAME` with `tools/exact_compare.py` (step counter) and a sampler (py-spy or cProfile) | split of the time per function; number of calls to `solve()` per volume; sequential share | table of the gains revised with measured figures |
| 1. Data model | replace the dictionaries of the mission and of the volumes by typed structures and contiguous arrays, without changing the calculations | `core` (now `radar/`) readable by a compiled kernel | frozen values identical at rel 1e-9 |
| 2. Compiled kernel | `solve_base` / `solve_look`, `detection.required_snr_db`, position losses, rasters of the volumes and of the sky | native kernel + Python path kept as the reference | identical at rel 1e-9; gain ≥ ×20 measured |
| 3. Optimiser and allocation | loop of the candidates, pruning of the dominated ones, allocation rule, secant of the re-plannings, in threads | `radar/plan/optimizer.py` and `radar/plan/allocation.py` on the kernel | identical; an N3 plan in < 5 s on 16 cores |
| 4. Planning service | permanent process, caches kept, input = state (attitude, targets, health), output = plan; incremental recalculation | service called by the mission-preparation tool and by the profile | plan on an event ≤ 1 s on the reference machine |
| 5. Planning ahead | queue of future plans along the commanded attitude; mission profile entirely exact | `radar/estimate/time_profile.py` without the fast estimate | 60 plans/s sustained; complete profile < 1 min |
| 6. On-board port (option) | deterministic code, bounded memory, real-time partitioning | certifiable kernel | out of the scope of this study |

The passage of phase 2 depends on the choice of language (open question): Numba keeps everything in Python but does
not go on board; C++ or Rust as an extension go on board but cost more to write.

## Validation and non-regression

A migration is accepted only if the new code reproduces the old one: the same verdicts, the same plans, values at rel
1e-9. The existing bench (`tests/test_snapshots.py`, `tests/update_snapshots.py`, `JOURNAL.md`) is the judge.

1. **Double execution.** The Python path stays in the repository as the reference. A flag chooses the path; a test
   compares both on every mission of `tests/missions/` and of `scenarios/`.
2. **Tolerance.** rel 1e-9 on the frozen values. A gap coming from the order of floating-point sums in parallel is
   corrected by a deterministic reduction, not by relaxing the tolerance.
3. **No refreeze during the migration.** The frozen values are not refrozen by a phase of the migration: a gap is a
   defect of the port. If a refreeze is unavoidable, it is noted in `JOURNAL.md` with its cause.
4. **Measure of speed.** Every phase records the time per N3 case, with the step counter and the machine used, to
   follow the real gain.
5. **Test protocol.** According to your notes: ask before every test, the full battery at most once a day or every two
   days, long calculations on the main PC.

## Risks and open questions

The main risk is that the real gain stays below ×10³: phase 0 will tell before any heavy investment.

| Risk | Effect | Countermeasure |
| --- | --- | --- |
| Gain of the compiled code lower than expected (NumPy already vectorised) | a plan beyond 1 s | profile first; aim at the algorithms (pruning, incremental) |
| Sequential share of the allocation | the parallelism levels off | review the secant of the re-plannings; allocation per face in parallel |
| Dense scenes (many volumes, tracks, jammers) | more than linear cost, test cases too small (4 volumes) | add a load mission to the bench |
| Floating-point gaps between Python and native code | false failures of non-regression | deterministic reductions, the same mathematical functions |
| A model still moving (V6.42–V6.44 not tested) | porting code that changes | start with the stable parts (radar equation, detection) |
| Two implementations to maintain | double work at every evolution | keep Python as the reference only for the time of the migration |

Questions to settle:

- [ ] Language of the kernel: Numba (quick to write, not embeddable) or C++ / Rust as an extension (embeddable)?
- [ ] Target values: plan on an event ≤ 1 s, 60 plans/s during a manoeuvre, lead of 1 s, profile < 1 min: keep or
      change?
- [ ] Reference machine: the main PC (16 logical cores) or a server of 64–128 cores?
- [ ] Order: do the migration before or after steps 5.5–5.7 and step 6.4 (radar in the loop)?
- [ ] Should the memory and the computing enter the fast estimate meanwhile, or does the estimate disappear with the
      migration?

## Next steps

The first step is the profiling: without it, every gain of this document remains an estimate.

- [ ] Settle the open questions above.
- [x] Run `tools/exact_compare.py` on `TEST_MOON_VELOCITY_FRAME` on the main PC (already pending) with a profiler,
      then a short N3 case and a long one (done as phase 0, 5 December 2026: runs A-C).
- [ ] Fill the table of the levers with the measured figures and confirm or revise the ×10⁴ aim.
- [ ] Decide how to cut phase 1 (data model) according to the hot spots found.
