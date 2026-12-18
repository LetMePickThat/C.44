# Audit 2 -- radar/loop, radar/rt, radar/track, radar/estimate (read-only, 18 Dec 2026)

Scope read: all of radar/loop (player, fastengine, track, confirm, replan, live_load, pointing, datalink, ground, beams
parts, fastsched snapshot/prune parts), radar/rt (play, replan interplay, mission update/relief, livesky, library,
geometry head), radar/track + radar/estimate (grep-level: caches, threads, constants; background.py in full).
Method: code reading, grep, pyflakes (static, no import), tomllib key check (script in scratchpad chk.py: every
P.get/P.meta/P.section literal and `_T + "..."` in the scope resolves in radar_system.toml: 0 missing).
Not read in depth: radar/track/tracking.py (2553 l.), estimate/cost_estimate.py, cost_profile.py, time_profile.py,
loop/journal.py, loop/outcome.py (only strays), loop/tables.py, loop/plan.py, loop/engine.py (reference engine).
Nothing run, nothing edited.

## 1. Previous fixes (afcdba4 / fix_Z) -- status

HELD (verified in code):
- Fix D keys moved to [tool.display.loop] (2543995): player.py:60-65, track.py:110, live_load.py:25 read
  `tool.display.loop.*`; toml has the 7 keys there; no stale `tool.loop.<key>` reference left in code or docs.
- `_flush_tracks` / `_trk_due` (player.py:248-260): every path that changes the engine after a step flushes first
  (check, hot_update, swap_plan, tick end); `_operate` resets `_trk_due`.
- Bounded memory for endless play: scheduler `bounded` / `record_pauses` / `prune_slots` (fastengine.py:511,661,
  fastsched.py:1182) -- query instants are all >= t_min as computed (k_c*q, band_t min, pending looks, pending conf
  stages); `forget_jobs` is called after the LiveLoad / ReuseMeter readers (player.py:585-588): order OK;
  `_status` trim, deques pruned by `_prune`, `known` pruned, `strays` pruned in `offer`, `_rot_cache`, ground cache,
  `RealTimePlans.log` / `HotPlans.log` trimmed.
- ReuseMeter and LiveLoad both keyed on (scheduler, generation) (play.py:345, live_load.py:106): hot-update renumbering
  handled in both.
- PRIO_CONFIRM single source (scheduler.py:49, confirm.py:56).
- GroundGate retry / not cached on failure (ground.py:41-59).
- C2 `set_change_instants` present in replan.py:404 (the headless call is in the uncommitted/patch list, sim/ -- not
  verified here).

KNOWN LEFTOVERS STILL PRESENT (pyflakes, same five items; track.py line moved 624 -> 652):
- radar/loop/fastengine.py:34 `PLAY_STEP_S` imported "for the callers" -- no caller imports it from fastengine (grep): remove.
- radar/loop/fastengine.py:411 `pp` unused (hot_update).
- radar/loop/schedule.py:339-340 `secs`, `g` unused (OnlineScheduler.__init__).
- radar/loop/track.py:652 `t_r` unused (TrackManager.open).
- (radar/rf/radar_model.py dead constants E_BUF_TRM_J, STAGGER_*: out of scope, not rechecked.)

## 2. New findings

Severity H/M/L; [?] = not verified by reading the other side / not run.

### M

M1. radar/rt/mission.py:471-480 + 187-217 (BackgroundRelief.get / LiveMission._frame_relief): frame relief can stay
stale for good [?].
  Scenario: a cross-frame relief job is running for rkey A; inputs change to rkey B; `get(B)` sees `job.done()` False,
  submits nothing and returns the older `done`; `_fr_last` is stored with rkey B and stale=True. At every later update
  `same` is True (rkey B) so `get` is never called again; `newer(B, ...)` compares `_done["rkey"]` (A, when the old
  job ends) with B -> never true. The relief of B is never computed; age keeps growing; `RealTimePlans._record` sets
  `_stale = age > 0` so the trigger "sky" re-fires every update_min_spacing_s (useless updates) until a volume input
  changes again.
  Remedy: in `_frame_relief`, when `last["stale"]` and no job for rkey is running (or `bg_relief._done["rkey"] != rkey`
  and the job finished), call `bg_relief.get(rkey, ...)` again; or make BackgroundRelief keep a `_want` and chain it
  at job end (as BackgroundSky does).

M2. radar/rt/play.py:311-345 (ReuseMeter._costs) + radar/loop/live_load.py:59-86 + live_load.take:106-108: three
`cp._streams(...)` per hot update ON the play thread, under the Player lock.
  `adopt` bumps `generation` -> the next `_take` runs `LiveLoad._costs` (1 `_streams`), the next `pl.take` runs
  `ReuseMeter._costs` which builds ANOTHER LiveLoad and calls `ll._costs(eng)` (2nd) and then `cp._streams` (3rd).
  The update itself was moved off the play path (RT-6b) but this part was not. [?] cost unmeasured (the display reads
  wait on the lock; the clock slows at x100).
  Remedy: compute the per-source cost tables once per (sched, generation) and share them between the player's LiveLoad
  and the ReuseMeter (one object on the engine), or compute them in `prepare_update` (worker) and ship them with the
  plan.

M3. sim/rv_link.py:121-129 (diff) + ui/common/radar_process.py:340 (worker.cap_fn): `feed_horizon()` is called by the
truth worker thread at every `StreamWorker.target` read and does `engaged()` = a scan of the whole scenario launch log
(`scn.launched_rvs(self._sc())`) plus `picture.resolve` each time [?].
  (a) cost: O(launches) per read in a tight worker loop, contending for the GIL with the engine (mass raid scenarios).
  (b) thread race: `self._sc()` is the live scenario that `inject` mutates on the radar thread; the worker iterates it
  unlocked (RuntimeError "changed size" or half-applied launch) [?] -- check that `target` is read under
  `stream.lock`.
  Remedy: cache the engaged set keyed on (scenario epoch / launch count), recompute on change (the radar thread
  can publish it with `publish()`), so the worker only reads a float.

M4. Latent deadlock, uncommitted gate (sim/radar_run.py ensure(), rv_link.feed_horizon): the truth is capped at
covered_to + LEAD_S while the engine may only advance to truth_end - sim.stream.lead_min_s (readable_to). Progress needs
LEAD_S > lead_min_s + log_step_s (10 > 2 + 1 today, OK). Nothing checks it: set `sim.stream.lead_s` <= 3 in the toml
and, as soon as a track-sourced RV is engaged, readable_to <= engine t forever (played: permanent TRUTH LAG;
headless: `run_to(t_run <= eng.t)` returns an empty segment in an endless loop, radar_run.py ~541).
  Remedy: cap = covered_to + max(LEAD_S, lead_min_s + log_step_s + one step) or validate the three keys at load
  (raise a clear error); add a progress guard in the headless loop.

M5. ui/common/radar_process.py seek branch (diff): `clock.seek` (-> `RadarPlayer.restart` -> `planner.check` ->
`HotPlans.update` -> `mission_at(t0)`, `nav(t0)`, `surfaces_at(t0)`) now runs BEFORE `world.seek` [?].
  For a seek forward beyond the views' end (`world.readable_to`) the restart's start plan, the GroundGate sample and the
  ship/sky state are read from the pre-seek truth/geometry views (clamped or raising, depends on `nav`), then not
  recomputed. Before the change the order was world.seek (ensure(t)) first. The reason for the swap (RV picture reset
  first) is valid; a seek back is fine (same record), a seek forward is the risk.
  Remedy: split the restart: reset the feed (`player._rv_src.reset(t0)`) first, `world.seek`, then the engine restart;
  or call `world.ensure(t0)` before `clock.seek`. Needs one on-screen check (seek forward past the truth's end with a
  live plan).

M6. Hot path, radar/loop/confirm.py:254-286 + track.py:736-748 (`detect` -> `associate` -> `_nearest`; `_is_known`):
per S detection (false alarms included, they are tracked like others) a Python loop over ALL live tracks, each
`_gate` building 6x6 matrices (`_view` -> `_predict`), then `_is_known` rebuilds `self.known` and loops all known and
all pending jobs. O(detections x tracks). [?] unmeasured; memory file performance-risks.md lists the radar in the loop
as HIGH. Remedy: cheap vectorised pre-filter (angle of d_in against the predicted directions of all tracks as one
array, refreshed per CMS cycle with the gate bound) before the exact `_gate`; keep `known` as arrays.

### L

L1. radar/rt/play.py:379-381 (ReuseMeter.take): two Python list comprehensions over every executed event of every
step (`sid` object array, `g_e`). Vectorise with per-source arrays (`_sid_arr[src]`, `g_src[src]` refreshed when `last`
changes). Hot path at x100 (thousands of events per step) [?].

L2. radar/loop/track.py:1143 (set_active_tracking): the "mode" event is scheduled at cycle floor(t/q)+1, but the
engine's scheduler is already at k_c = cycle_of(t + lookahead_s) (lookahead 2 r_max / c >> q = 10 ms) -> the event is in
the past of k_c, `cm.due(k_fin)` never matches it: it sits in `due_ev` for ever (one entry per operator AT action,
dropped at the next plan swap `adopt`) and the choice only takes effect at the next level event (<= cms.period_s +
latency_s ~ 1.1 s later), not "at the next manager cycle" as documented. Played and headless behave the same
(deterministic). Remedy: schedule at max(floor(t/q)+1, k_c+1) (model change: bump MODEL_VERSION) or fix the docstring.

L3. radar/loop/player.py:762 `set_rv_source` calls `source.reset()` (covered_to = 0.0) not `reset(float(self._eng.t))`
(uncommitted change only fixed `restart`). Harmless at startup (t = 0, no engaged track) but wrong if the source is
(re)attached mid-play. One-word fix.

L4. radar/loop/track.py:1279, 1366 and radar/loop/confirm.py:278: the range cell `0.15 / sig_bw_mhz` (km) is a rounded
c/2 (0.14990 exact: 0.07 %) written three times, a physical constant buried in code, partly a different formula from
the planner's range resolution (`rm.range_resolution_m`). Use C_KMPS / (2e6 * B) or one helper next to
`K_ML_KU`. (Changes floats: model change.)

L5. Constants buried in code (rule 13), design values rather than system values, to decide with the user:
loop/track.py:444 (4096 look_upd), :1256 (200000/100000 runs), :1376 (100000/50000 hits); confirm.py:242 (4096 rot cache),
:375 (200000/100000 runs); loop/pointing.py:47 (4096 slices); loop/ground.py:23 (64); loop/tables.py:37 ROWS_MAX;
rt/geometry.py:46 `_COUNTS_MAX`, `_MARGIN_DEG`; track/tracking.py:85 `CLUSTER_N = 7` and :575; estimate/cost_estimate.py:696
`ECLIPSE_PASSES = 3` (a model value), :1242 `ASYNC_RESUBMIT_S`; estimate/cost_profile.py:37 `CACHE_MAX`,
calibration.py:34 `CACHE_MAX` (while `INSTANT_CACHE_MAX` is a toml key: inconsistent); track/repoint.py:53 `C_MPS` second
definition of c (loop/interface.py:32 says it is "the one definition"). Of these only ECLIPSE_PASSES, CLUSTER_N and
C_MPS are model-relevant.

L6. Unbounded or weakly bounded module caches [?]: rt/geometry.py:43 `_LATTICES` (FaceLattice CSR per (window, f,
spacing): no LRU, large per entry); estimate/cost_estimate.py:421,531,550,551 `_TABLE_CACHE`, `_TRACK_TABLE`,
`_TRACK_STATES`, `_TRACK_TSYS` (no cap, tuple keys with floats); rt/livesky.py:320,321 `_layers`, `_fixed` (one entry per
(band, f, sll, n_cells) / jammers, never evicted; discrete sets in practice); cache dir `lib_*.pkl` files accumulate
one per key (rt/library.py:_path, no cleanup). Remedy: LRU like `_keep` in library.py.

L7. radar/loop/datalink.py:57-83: `LinkPicture._pending` is drained only by `at()` / `summary()`; the engine process
polls it every BOX_PERIOD_S, but any other consumer of RadarPlayer (tests, a future headless Player) that never reads
`datalink()` / `uplink()` grows it without limit (one message per track update per step). Remedy: `_apply` also from
`push` up to the newest sent instant (+ latency window), or cap.

L8. radar/loop/track.py:472, track/trackfile.py:155 bare `except Exception: return False` around `Sphere._mask`:
an error silently turns a TWS track into Ku (TrackManager._mode_for) with no log. Log once.

L9. radar/rt/play.py:378-384 and 446-449: `HotPlans.request` hands the mission dict (`deep=False`) to a thread worker in
"thread" / "sync" mode and `LiveMission.update(copy=False)` calls `_md.normalise_tracking(mis, migrate=False)` on
shallow copies: "nothing nested is changed" is not verified [?] (the default worker is a process: safe there).

L10. radar/rt/library.py:93-103 `_stamp()` caches `values_stamp()` per `id(P)`: an in-place edit of P (hot toml edit
through the GUI) keeps the old stamp and libraries keyed on it [?]; confirm that P is replaced, not mutated, on reload.

L11. radar/estimate/background.py:134-167 `pause_estimate`: `_PAUSE["on"]` is set before the suspended list is built; a
resume racing a suspend from another thread leaves processes suspended (the atexit hook only helps at exit). Also
`Tracker.start` entries never `done()`/`cancel()`-ed after an exception stay "pending" for ever. Rare.

L12. Stale text / annotations: loop/track.py:873 `_merge_duplicates(...) -> None` returns a dict; track.py:1460 a stray
trailing comment "(UL-CORR) its LNK number, or None" after a closing brace; loop/replan.py:15-20 docstring still
describes RealTimePlans second; unused `Replanner.log` / `BackgroundReplanner.log` / `PrecomputedPlans.log` lists
unbounded (tiny).

L13. Duplicated logic: trackfile.in_volume duplicates TrackManager._in_volume; the aperture/face geometry helper
`_face_of_scalar` duplicates `optimizer.face_of` by design (documented), keep in sync via a test.

### Determinism (played vs headless) -- notes, no new defect found
- Publishing/gating granularity differs (per step in the Player, per `run_to` stretch headless) but gating only decides
  WHEN the truth computes, not WHAT: picture.state(t) reads messages <= t - LEAD_S, all of which exist once
  covered_to >= t - LEAD_S. Equivalent as long as M4's inequality holds.
- GroundGate (ground.py) returns "no surface" for a sample the world cannot give yet (played, TRUTH LAG race);
  headless never hits that. Said once in the log, counted (n_errors): accepted by C3; a played run that logged it is
  not bit-equal to headless for those looks.
- BackgroundSky / relief age (livesky, mission) depends on wall time by design (sky_age_slow_s): known, not a defect.
- Operator AT action (L2): same effect in both.

## 3. Uncommitted diff (player.py + rv_link / radar_run / stream / radar_process)

player.py (2 hunks): `reset(t0)` and `publish(st.t1_s)` after `push`: correct place (under the lock, after the push, so
the picture holds the step's messages and those of the tracker's lookahead cycles). No regression seen in the
player itself. Residual: L3 (`set_rv_source`), M3-M5 above. MODEL_VERSION is still 6.69.0: the gate changes when the
truth computes while a track-sourced RV is in flight and so the played results of RV scenarios (rule 14: bump + change
log, rule 15: Decision_journal / Roadmap / MVP_progress) -- to do at commit time. The repo-level fix list in
Working_notes/fix_Z_integration.md section 5 (headless `set_change_instants`, `retake`) still needs the owner's call.
Untracked files in scenarios/ and tests/test_history.csv are run artefacts (rule 7: local exclusion in
.git/info/exclude, not .gitignore).
