# RMPv2 fidelity and speed measurements (7-8 December 2026)

Measurement scripts of RMPv2 step R1 g (Documentation/RMPv2_specification.md, Decision_journal.md "Phase 6,
7 December 2026 (late)"). Run from app/ (python tools/rmpv2_fidelity/<script> ...). Test values only.

| Script | What it measures | Needs |
|---|---|---|
| `engine_vs_plan_loads.py [T_s]` | transmit time share per face, band and class: online scheduler (engine) against the plan's rho (`radar.plan.scheduler._classes`), over 600 s by default (a whole number of calibration intervals), the calibration also by count (spec section 8); the +24 % search gap was found with it | TEST_MOON_KKV_ATTACK with its plan cache (exact calc at t_nav) |
| `scan_vs_plan_split.py` | splits the search gap into cause A (5-deg scan bins) and cause B (lattice pointings vs analytic positions), pointings per 5-deg theta group | idem |
| `scan_tx_vs_plan.py` | scan frame transmit time / revisit against the plan's time_fraction on two small missions, mean of the 3 frame shifts and each shift (9 Dec 2026: x1.0000, shifts x0.94-1.04) | none |
| `b1e_live_cost.py` | B1-e decision 4: live cost of counting the fast estimate on the scan lattice (0.2-deg raster masks, sky keep, positions_table cold / warm) against cost_estimate.live_allocation (first visit / cached profiles), TEST_MOON_VELOCITY_FRAME at 5 instants | none; ~12 min; 9 Dec 2026: +2.8 to +3.5 s per instant (masks ~1 s, lattice cold ~2 s, warm 0.12 s; raster 0.7 s once) against a live estimate of 2-21 s cached, 64-181 s first visit |
| `b1e_path_a.py` | B1-e-3: path A of the fast estimate alone (instant profile switched off) against the exact run, exact / estimate per volume and face, with the lattice scale and with the analytic count | the pickle of tools/exact_compare.py (tools/.exact_compare.pkl); ~5 min; 9 Dec 2026 TEST_MOON_VELOCITY_FRAME: SP 2.99 -> 2.77, S01 0.91 -> 0.86, S02 0.85 -> 0.80, S03 3.36 -> 1.00 |
| `b1_lattice_count.py` | option B1: optimizer.positions_table replaced IN MEMORY by the real lattice count, 9 test missions x (analytic, lattice): run time, positions / time / energy per sector, verdict state changes; writes b1_result.txt next to itself | none; `python tools/rmpv2_fidelity/b1_lattice_count.py . 3` (3 missions at once; the script sets RADAR_MAX_WORKERS=1: the replacement lives in its worker only, the exact calculation's own pools would count analytically (the 8 Dec night and morning runs were void for that reason); ~2-3 GB per mission, ~1 h 30 for the 9 lattice runs on the main PC; every finished run is kept in b1_partial.jsonl and a rerun resumes; never beside an N3 or a GUI calculation) |
| `engine_speed_split.py` | engine speed over 100 s of TEST_MOON_KKV_ATTACK: scheduler / oracle / outcome times, S slot share against the model | KKV plan cache |
| `fast_engine_speed.py` | R1 g-4: fast engine against the Python engine, headless and played, speed x and counts: `python tools/rmpv2_fidelity/fast_engine_speed.py "scenarios/TEST_MOON_KKV_ATTACK.json" 300` | KKV plan cache (main PC) |
| `engine_profile.py` | cProfile of the engine: `python tools/rmpv2_fidelity/engine_profile.py . "scenarios/TEST_MOON_KKV_ATTACK.json" 20` | KKV plan cache |

Note (8 Dec 2026): the TEST_MOON_KKV_ATTACK exact calculation kept in the work file predates V6.53.3 (fix A): redo it in RMP
before the scripts that need the plan cache (the rebuild is refused otherwise).
