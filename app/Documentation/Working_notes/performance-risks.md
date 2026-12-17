---
name: performance-risks
description: "risk that the final model is too heavy for a current PC: measured figures, ranked risks (6.4 radar in the loop, Pmiss time profile, Monte-Carlo, memory, R3 re-plans) and their planned remedies"
metadata:
  type: project
---

Assessment asked by the user on 10 Nov 2026 (machine: 16 logical CPUs). Keep it in mind when framing 5.5-5.7 and phase 6.

**Measured, under control (low risk):** scenario propagation (moon 1.1 s, Jupiter 310 bodies 2.6 s, 1011 bodies
1.4 s); 3D playback 0.10 s per instant (light playback), 1.2 s per full rebuild; fast estimate ~0.2 s per instant, cost
profile 3-5 s per volume once; exact run of one mission at one instant 1.5-9 min (N3 cases 56-540 s, 8 workers).

**Phase 0 profile (5 Dec 2026, py-spy, V6.53.2; detail in app/Documentation/archive/Migration_fast_architecture.md):** exact TEST_MOON_VELOCITY_FRAME now 11.7 min (was 39-52), ~4.2/8 workers busy, 82 % in the Ku budget (detected_snr_quantiles recomputed per margin though it scales exactly with snr_mean; s2_vec dense Gauss-Hermite arrays); time profile 283-345 s per instant, 50 % Moon clutter (dense directions x ring points, numpy temporaries), 29 % sky sums (already Numba); N3 case redundancy_demo 92 % Ku budget. Advice given: algorithm first, then Numba fused kernels; Rust and GPU not worth it now (FP64 1/64 on RTX 4080). User decision pending.

**Risks, most serious first:**
1. **6.4 radar in the loop: HIGH if naive.** ~4 faces x ~1000 positions per revisit + tracks = hundreds to thousands of
   looks per scenario second, millions per hour of scenario; the full RF model per look in Python (~1 ms cached) =
   tens of minutes to hours per run, plus cache memory. Remedy (planned): 6.5 fast models = per-waveform / per-angle
   tables interpolated and numba-compiled, done BEFORE or WITH 6.4, not after.
2. **Pmiss time profile: HIGH (measured 30 Nov 2026 on TEST_MOON_VELOCITY_FRAME: 270-470 s per instant, 25-45 h for its 335 instants; the relief of the fast estimate recomputes its exact plans at every instant, its cache key holding the ship-frame volume and the sky; a 1 deg tolerant relief cache would give about x2-3 on that lunar case; user: no change for now).** Former note: One exact run (1-8 min) per flagged instant = hours for a few
   tens of instants. Remedies: the fast estimate (now ~20 % with the cost profiles) everywhere, the exact run only at
   flagged instants, a cap on exact runs (open question 3), a run cache on disk (C5).
3. **Monte-Carlo (5.4): MEDIUM.** Already heavy, not profiled yet; acceptable because on demand only.
4. **Memory: MEDIUM.** An N3 once filled 60 GB (absolute-precision rule, removed); optimiser range caches ~50 MB per
   process x 8 workers; 6.4 would multiply the caches if unbounded.
5. **R3 confirmation re-plans: LOW-MEDIUM.** Up to 4 re-plannings per degraded volume (1.5 -> ~3 min on the test case);
   a mission with many degraded volumes could double or triple its run time.

**Exact result at every instant, stored (quantified 13 Nov 2026, user: future implementation where each instant is computed exactly and possibly kept in the file):** measured on TEST_MOON_VELOCITY_FRAME (4 volumes, Moon, t = 0): one exact result 261 kB JSON (sectors 84, peak 55, verdict 38, tracking 29 kB) / 35 kB gzip; + the 7 252 search dwell durations for the Timeline 79 kB / 17 kB gzip; total ~340 kB raw, ~52 kB gzip per instant. Instants over 6000 s with the profile rule (2 deg turn, at least every 60 s): ~120 in lunar orbit (period ~9 200 s, ~235 deg in 6000 s), 150-300 with attitude manoeuvres; 1 per second = 6000. File: 120 instants ~41 MB raw / ~6 MB gzip, 300 ~100 / ~16 MB, 6000 ~2 GB / ~310 MB. Duration of a mission does not matter today (one exact result kept, one instant). Remedies: a compressed side file (as the simulator .npz journal) indexed by instant, only the summary verdict per instant in the work file; dedupe what does not change between instants (to measure). TIME dominates the size: 39-52 min per exact instant on TEST_MOON_VELOCITY_FRAME (V6.44) = 80-100 h for 120 instants: plan reuse between neighbouring instants is decisive (see risk 2).

**Memory of the fast estimate (measured 14 Nov 2026, E2):** TEST_MOON_VELOCITY_FRAME peak 20.4 GB at t = 0 (surface clutter as a dense directions x ring-points matrix for a whole-sphere volume) -> 4.1 GB after blocking (CLUTTER_BLOCK_ELEMS) and one worker process for the estimate; 2.9-4.8 GB at other instants, no growth across instants. Target <= 8 GB (machines 32-64 GB). Duration still ~9 min at t = 0 (2 min for SP instant profile): open.

**Proposal made to the user (not decided yet):** set a target duration per use (e.g. Pmiss < 1 min interactive, a
1-hour scenario with the radar in the loop < 10 min) to steer these choices. See [[radar-roadmap]],
[[next-session-reminders]].

RV launches (6 Dec 2026, step C6): a 128-RV salvo costs 7.9 s for 90 s simulated (1 RV 0.12 s); the per-RV Python loop of propagate._rv_control dominates; remedy = compile it (numba) if big salvos must run live.

**TEST_MOON_RV_ATTACK exact calculation (7 Dec 2026, 2 volumes, t_nav 330 s, main PC, clean run):** 7287 s with the saturation table: sectors + passes + relief re-run up to the peak 1743 s (each full assembly ~2.5-3 min, the relief re-runs the whole mission: ~x2), saturation table alone 5544 s (76 %), redundancy 0.1 s. Saturation table now off by default (mission key compute_saturation, user 6 Dec); calculations resumable from checkpoints (infra/checkpoint.py). Remedies if needed: fewer assemblies in the saturation bisection, relief re-run reusing the first pass's assemblies.

**Truth stream cost (14 Dec 2026, tools/rtt_live_cost.py, RTT-0):** LiveSim x300-x7800 with few RVs; MASS_RAID x15, 128-RV salvo x18 mean, ~x1 worst 1 s chunk while the salvo flies; first-use numba compile stall 5.4 s. RTT-1a: compile the RV guidance, warm up at load.
**After RTT-1a (15 Dec 2026, a67a729):** RV kernel + parallel + compiled RK4 with thrust: MASS_RAID worst 10 s window x116, 128 salvo x100 (limit); stall gone with the numba cache.

**RT-PERF (15 Dec 2026, Player live updates, TEST_MOON_BASIC, tools/rt_play_probe.py):** commits b2fc5eb, 04fb5ee,
9561c84 (V6.59.2, values equal to the bit). x10: updates 9-16 s -> 4.7-6.1 s, start 33 -> 22 s, pace over 60 s
x2.2 -> x3.7 (x5.8 after the start). x1: x0.54, the load / sky triggers ask an update at each adoption (every 3 s),
each 6 s of compute for 3 s of lag (update_lag_wall_s): the play holds. Target 3 s per update not reached; lag
values (update_lag_wall_s, lag_max_s) are the user's call.

**RT-PERF continued (16-17 Dec 2026, TEST_MOON_MASS_RAID at x10, engine-bound):** oracle per-instant values computed
once per instant (2d5b6c8, look 0.23 -> 0.07 ms, x2.9 -> x3.7), beam losses built once per beam (42ac4f3, x3.9),
per-instant values batched for a fast-engine round + characterisation memo (5a35234, x4.12); results equal to the bit
or to rounding. TEST_MOON_BASIC updates 3.9-5.3 s, x8.2. Open: the start (22-28 s); target x10 held not reached on MASS_RAID.
