# Audit pass 2 — radar/plan, radar/rf, radar/*.py (read-only; no test run, no import)
Base: HEAD 2543995 (after afcdba4). Scope has NO uncommitted diff (git status: only radar/loop/player.py, sim/, truth/, ui/common/radar_process.py are modified).
Method: reading, grep, ast scans (scratchpad dead.py / keys.py), pyflakes on radar/plan + radar/rf, git log/diff.

## 1. Previous fixes / known leftovers
- pyflakes radar/plan + radar/rf: ONE warning left, optimizer.py:4148 "redefinition of unused 'redundancy'" (known false positive of Fix F: the same function imports `redundancy` at 4087 and again at 4148, and `_red` at 4082). Harmless; L: use `_red`/one import to silence it.
- Fix D 7.5 PRIO_CONFIRM = (2, 0) (scheduler.py:49): holds (used at both literals; radar/loop/confirm.py reads sch.PRIO_CONFIRM).
- MODEL_VERSION 6.69.0 (radar_model.py:1050) = header line 4 = top change-log entry. Change-log chain checked by script: 112 entries, no duplicate target version, chain continuous 6.0.0 -> 6.69.0.
- STILL OPEN (listed in section 3 of fix_Z_integration.md, unchanged): radar_model.py E_BUF_TRM_J (1180), STAGGER_N_PRI (1273), STAGGER_SPREAD (1274) are read nowhere (grep over the whole app: only their definitions; the comment at 979 still says "E_BUF_TRM_J = 5 J [?]" while the key is 25 J). The user decided 18 Dec to keep "stagger keys": then the constants stay dead but the toml keys waveform.stagger_n_pri / stagger_spread have NO effect (Parameter_traceability.md:259-260 still says they set the stagger) -> misleading doc. [verified]
- radar/loop pyflakes leftovers are outside this scope (not rechecked).

## 2. New findings (severity H/M/L)

### M1 infra/params.py:154 `_FINGERPRINT_SKIP` used for checkpoint validity (infra/checkpoint.py:43) — values the exact plan reads are skipped
Skipped prefixes include tool.mission_defaults., tool.redundancy., tool.confirmation., tool.frames., tool.montecarlo., tool.profile., tool.loop., sim. Read at compute time inside my scope: optimizer.py:104-106,128 (res_max_m, range_min_frac, fa_per_rr, surface_guard_km), radar_model.py:1234,2143-2144 (rx_sll_db default, eps_min/max defaults), redundancy.py:67-71 (RELIEF_ON, COVER_*), optimizer.py:603 (tool.confirmation.ku_sig_bw_mhz), frames.py:73 (sim.sun_radius_km), montecarlo.py seed/n_min/... (tool.montecarlo.*). Scenario: an interrupted exact run leaves a checkpoint folder; the user edits e.g. tool.redundancy.cover_min or tool.mission_defaults.range_min_frac in radar_system.toml; the fingerprint is unchanged (only MODEL_VERSION and non-skipped keys count) -> the resume reads the stale parts (sector plans, relief, redundancy) without notice. The skip list's comment says it is "values a derived file (cost_table.json) does NOT depend on": right for the cost table, wrong for checkpoints. values_stamp() (_STAMP_SKIP, much narrower) is the correct model. Remedy: checkpoint.fingerprint uses values_stamp (or a union), keep _FINGERPRINT_SKIP for the cost table only. Same question for cost_table.json vs tool.confirmation.* (Ku look sets feed the fast estimate's track costs) [?].

### M2 radar/rf/geometry.py:39 `VIZ_FREQ_GHZ = tool.display.viz_freq_ghz` drives computation, but tool.display.* is outside values_stamp AND the fingerprint
radar/estimate/cost_estimate.py:351 and :709 use it as the DEFAULT f_ghz of estimate_sector_faces / allocation_demands (all production callers: cost_estimate.py:1061/1065, calibration.py:133, prep_tab.py:1943 do not pass f_ghz). The toml comment says "viz-only scan limit and of the fast estimate". A change of the key changes the fast estimate (allocation demands, calibrations, time profiles, flight plans) but not values_stamp -> stored profiles / plans stay "valid". Remedy: move the key out of [tool.display] (e.g. [tool.estimate]) or pass the frequency explicitly from a stamped key.

### M3 radar/rf/environment.py:167-179 `ship_fingerprint()` omits the material VALUES
It hashes MATERIAL_NAMES / MATERIAL_REGIONS but not ship.materials.<n>.emissivity / t_phys_k, which `_build_tables` uses (`m.eps_t(b)` -> epst_*, sepst_* tables, :367-368). Editing an emissivity or physical temperature in radar_system.toml leaves cache/radar/rf/structure_cache.npz "current" (cache_is_current() True) -> structure noise computed from old values (and the cache is only rewritten for the default file). Also `_ORIGIN_OFFSET_M` (:299) and the table algorithm are covered only by the manual `algo = 3`. Remedy: add {n: (emissivity, t_phys_k)} for all materials (and _ORIGIN_OFFSET_M) to `vals`.

### M4 radar/plan/redundancy.py:572 relief_cached key misses g["face_elec_mw"]
check_ship (:509) forwards face_elec_mw (the operator's per-face cap) into find_redundancies, mission_signature (:122) includes it, but the cache key `gk` keeps only spectrum_exclusions_ghz. Changing the cap leaves the cached relief package (findings / notes) from the old cap in the estimate until restart. Remedy: add face_elec_mw (and nav if read) to gk. [?: effect on `relief` itself not traced; findings certainly]

### M5 radar/plan/redundancy.py:548-562 `_relief_done` caches a FAILED relief permanently
`except Exception` -> empty package stored in _R_CACHE[k] (kept until >64 entries). A transient failure (MemoryError, worker killed, cancel surfaced as an Exception) is then returned as "no relief" for the same key, with no log. Remedy: do not cache the failure (pop k, log once), or store with a retry marker.

### M6 rule 14/15: played results change without a MODEL_VERSION bump (outside scope, seen in the uncommitted diff)
sim/rv_link.py (RvSource.publish / feed_horizon / reset(t0)), radar/loop/player.py:517-520 and truth/propagate.py (_tgt_memo, audit 5 C1/P8) gate the truth stream on the radar feed ("TRUTH LAG") -> track-guided RV flights change; radar_model.py still 6.69.0 and the change log has no entry. Also commit 2543995 (P11, UplinkSource.messages_to) was not versioned (claimed bit-equal). Remedy: bump to 6.69.1/6.70.0 + entry at commit time. [rule 14]

### L1 rule 13 — constants affecting results buried in code
- radar/plan/montecarlo.py:1068 default_rng(0), :1094 default_rng(12345), :1113 default_rng(54321) and sample counts n=4000 (:1067, miss_chain_pds n=4000): fixed seeds/sizes of "deterministic analytic budgets" not in toml (kappa, snr_ref, miss chain). Changing them changes plan margins.
- radar/plan/optimizer.py:1356 CONFIRM_TOL = 0.005, margin.py:56 TOL = 0.005, validation.py:74 TIGHT_TOL = 0.005 (three copies of the same tolerance, comment says "margin.TOL"; drift risk; they set the plan verdict / replans), validation.py:71 VERIFY_EXTENSIONS, margin.py:57 G_MAX.
- montecarlo.py:119 HORIZON_REVISITS = 10, :128 K_MAX_LOOKS = 20000 (cuts looks "pessimistically", flagged), detection.py:43 _N_PHASES = 16 and :44 _STEADY_SHAPE = 1e4 (Pd law accuracy), scanorder.py:39 MORTON_BITS = 16 (scan order = revisit spread), antenna.py:71 FAR_PROFILE_STEP = 0.5, environment.py:299 _ORIGIN_OFFSET_M, :452 _FAR_STEP_UV, :554 _SUB_NEAR_STEP (the last three shape the stored noise tables; not in any stamp), allocation.py:173 TRACK_AFTER_SEARCH = 1000 (tier encoding, fine).
- geometry.py:44 SHIP_LENGTH = 1.1 (scene unit, scaled by ship.length_m: OK), geometry.py:1247 MOON_RADIUS_KM = 1737.4 (display texture helper only; used by tools/scan_viewer_3d.py; sim.moons has the value).
Remedy: toml keys under [tool.*] for those that move results; one shared tolerance.

### L2 dead code (rest of the leftover scan; defined, never referenced anywhere in app/)
radar/rf/frames.py:312-313 POPUP_FIELDS, POPUP_RESOLVED; radar/rf/geometry.py:126 `_compact`; radar/rf/hold.py:49 LATE_FACTOR (and toml tool.display.hold.late_factor: key read, constant unused), hold.py:56 COLOR_STRUCTURAL (same, color_structural). Plus the three radar_model constants of section 1.

### L3 montecarlo.py:1664-1672 `_worker_init` ships only the 6 module sizes (_SIZES) to workers; any other module global changed at run time by tools/robustness.py is not propagated to spawn workers (Windows). Today results equal sequential per the comment; fragile. [?]

### L4 Caches
- radar_model.py:2147 `_SECTOR_AREA_CACHE` unbounded dict keyed on float pairs (endless Player / sector editing grows it; tiny entries). optimizer.py:1273-1282 `_LAWS/_LAW_LIST` interned look laws never released (keyed on tuples of pos_l/pos_w; `release_memory` (optimizer.py:3283) does not clear them nor _SKY_CACHE, _KEEP_CACHE, _ORDER_CACHE, _LATTICE_CACHE although its docstring says "empty this process's calculation caches"). hold.py:_plan_sectors caches reach tables on `plan_result is` identity: an in-place mutated plan dict (hot update) would be stale [?].
- optimizer.py:1286 _parts_cached docstring: "module constants are assumed fixed for the life of the process" — true now (no P reload), but a P hot-reload would break all lru_caches silently.

### L5 frames.py:163-165 quaternion validation passes NaN: `abs(sqrt(nan) - 1) > tol` is False -> a NaN quaternion (or NaN r_km / v_kms, :190-196, all comparisons False) is accepted as valid. Remedy: `not (abs(...) <= tol)` / np.isfinite checks. [verified by reading]

### L6 scheduler.py:189-237 `_timeline`: if a class had period 0 (search with dwells or `count` > 0), `step = 0` -> `while t < horizon` never advances (infinite loop). Guarded only by upstream validation (rr_target > 0) [?]. Also the recharge pause is applied after the next task is popped, so a higher-priority task released during the pause waits behind it (model simplification, undocumented).

### L7 Docs / comments
- radar_model.py change log is split in two blocks: top block (line 13) ends at "V6.65.0 -> V6.66.0"; the newest entries V6.66.0 -> V6.69.0 are after MODEL_VERSION (lines 1052-1110) and the oldest (V6.0.x) at 911-1000. Chain is valid but a reader of the file top misses 6.67-6.69. Remedy: one block.
- radar_model.py:979 comment E_BUF_TRM_J = 5 J (value 25 J since 20 Oct, [V]); Parameter_traceability.md:259-260 stagger rows claim an effect (see section 1).
- scanorder.py:21 states the RADARv5 scan visualizer "was read for ideas" (rule 3: v5 obsolete, never read) — historical wording, reword.
- radar/loop/schedule.py / fastengine references in radar_model.py comments (145,166) are fine (modules exist).

### L8 optimizer.py:1775,1827 `for pt in set(pats)`: iteration order of a set of pattern objects varies by hash/run, but both loops are order-independent (min-reduction / disjoint row writes): result unaffected; use dict.fromkeys(pats) to make it provably deterministic.

## 3. Checks that came out clean
- RNG: every Monte-Carlo draw is seeded from (seed, index[, rep]); worker results gathered by index (`_gather`), not completion order; scheduler uses random.Random(SEED); no time/uuid in results except runtime_s / stage_s fields in the MC result dicts (non-deterministic by nature: keep them out of any frozen/hash comparison).
- All literal P.get/P.meta keys in the app exist in radar_system.toml (script keys.py); the only toml leaves whose last name appears nowhere in code are dynamic ones (sim.moons.*, sky.*earth*, compute.*_Ku/_S, tool.display.radar_* start states built by name) — [?] for tool.display.radar_* (5 keys, only docs name them).
- antenna cache key (input_key) covers all inputs incl. R_MAX/R_STEP/PHI_STEP/FIT_TOL/FAR_STEP; detection steady-curve store keyed on law version + SNR grid.
- No bare `except:`; broad `except Exception` only at optimizer.py:4098 (re-raises pgr.Cancelled first), redundancy.py:537/555/591/625, validation.py:454 (all commented).
- Old-model leftovers: no ui/suite, gui/, plan_gen references in radar/plan or radar/rf.
