# Volume hold display -- showing a watched volume the radar can no longer hold

Study and proposal, 13 December 2026 (user question: "when an attitude change makes a volume impossible to hold, how do
we show it to the user? Study options, including a variant of the gauges developed earlier: green in the ranges held,
red for the part not held"). No code written; values marked **[D]** are proposals for the user to set.

**Status (14 December 2026):** the recommendation and the values of section 6 were validated provisionally by the user
on 13 December 2026, and **H1 + H3 are coded** (`e68db93`): `radar/rf/hold.py` (`HoldMap`), the label line in
`ui/common/sim_view.py`, the values in `[tool.display.hold]` of `radar_system.toml` (status V since the user's go of 14 December 2026, still provisional, to review after use; the keys drop the
`hold_` prefix of section 6, e.g. `tool.display.hold.grid_res_deg`, plus `color_transient` / `color_planned` /
`color_structural`). H2, H4-H7 not done.

As coded (14 December 2026), H1 differs from the sketch of section 2.1 in three points: the map is on the planner's
ship-frame raster (`radar/plan/optimizer.Sphere`), the volume resolved at t with the navigation at t
(`frames.resolve_sector`), not a raster in the volume's own frame built once; `NOFACE` also covers a direction where
the plan played has no pointing (seen at the plan's attitude it lay outside every face) or whose plan face can no
longer scan it at t (counted as not transmitted: the RT-5 face handover of `tool.display.rt.handover` is not taken
into account); the regime is "transient" when the attitude turned by more than `tool.loop.replan_attitude_deg`
(2 deg) since the plan played (in the Player the instant of the last update asked, `t_asked_s`), "planned" otherwise,
whatever the model played. The Player's default model is the real-time model since RT-6 (`Realtime_pointing_model.md`
section 12), whose updates follow every 1 deg of turn (`tool.display.rt.trigger_turn_deg`).

---

## 1. What "not held" means

A watched volume (mission sector) asks for a range `range_km` in every direction of its angular extent, revisited
every `rr_target_s`. It is **held** in a direction when, at the instant shown, the radar actually scans that direction
out to the asked range at the asked revisit. It is **not held** there for one of five causes:

| Code | Cause | Where it comes from | Granularity |
|---|---|---|---|
| `NOFACE` | the direction, turned into the ship frame by the attitude at t, lies outside every face's scan-limit cone, in the rear dead cone, or outside the mission's eps window | geometry only: `radar/rf/geometry.scan_margin` / `_coverage_margin`, `optimizer.face_of`, the attitude (`truth.attitude("ship", t)` in the display, the radar's own navigation in the engine) | per direction |
| `MASKED` | a face can scan it but the ship's structure blocks it (blockage loss above `env.BLOCK_MASK_DB`) | `radar/rf/environment.blockage` per face, fixed in the ship frame (as `optimizer._environment` uses it) | per direction |
| `SHORT` | scanned, but the range reached is below the asked range: the waveform was reserved at the planned scan angle theta_i and is played at the true angle theta (gap A2), so the range held is `R_plan x h(theta) / h(theta_i)` (`radar/loop/outcome.py`: `+40 log10(h(theta)/h(theta_i))` on the SNR, i.e. range proportional to h); after a re-plan, the plan's own share held (rho, reach at full pulse, the ground) | `outcome` scan factor, the plan result, `geometry.held_ratio_function` (mission prep) | per direction |
| `LATE` | scanned at the right range but not often enough: the time since the last search look on the scan position exceeds the asked revisit | `RadarPlayer._rev_last` (per scan position, already kept for `played_rr`), `played_rr()` p99 per volume | per scan position, per volume |
| `SHED` | the scheduler dropped the volume's tasks: thermal shedding of the face (P5 then P4 by `search_priority`, `FaceThermal.level`), looks lost by rotation (`lost_per_s`, gap A3: a pointing turned beyond its face is not transmitted, no handover before gap B; since RT-5 the look is handed to the face that sees it, `Realtime_pointing_model.md` value #40) | `RadarPlayer.thermal()`, `rates()["lost_per_s"]` (per face today) | per face, per volume (after a small change, see 3.3) |

Two regimes matter for the display, because they do not have the same meaning for the player:

1. **Transient** (between the turn and the re-plan): the plan is still the previous one; the pointings follow their
   volume (gap A1), those beyond the face are lost (A3), the others lose range at large scan angles (A2). The re-plan
   comes when the ship has turned by `replan_attitude_deg` (2 deg) and settled (`replan_settle_dps` 0.5 deg/s, at most
   `replan_hold_max_s` 30 s later). This state may resolve by itself. (This is the rule of RULES LIGHT online,
   `tool.loop`; with the real-time model, the Player's default since RT-6, a live update is asked at every 1 deg of
   turn and adopted a lag later, `Realtime_pointing_model.md` sections 12-13.)
2. **Planned** (after the re-plan): the new plan already knows that part of the volume is out of every face, masked,
   short or shed; its result's verdict says NOK / DEGRADED (`results_tab.achieved_of`, already shown as the second
   label line in red). This state lasts until the attitude changes again.

And one category that is **not** an attitude problem: the **structural** holes known at mission preparation (a full
sphere always has its rear dead cone; the mission prep's range gauge already shows them in red). They must not raise
an alert in the play; they are shown as the baseline (proposal: grey hatch, not red, see section 6).

Volumes in the `ship` frame (e.g. TEST_MOON_RV_ATTACK S02) never move against the faces: an attitude change cannot un-hold them
geometrically (only the sky, the ground and the load can). Only volumes in the `inertial`, `equatorial`, `rtn`,
`velocity` and `limb` frames (e.g. S01) are concerned by `NOFACE` / `MASKED` / `SHORT` from a turn.

---

## 2. Detecting it live, and what it costs

### 2.1 Per-direction hold map (the geometric part: NOFACE, MASKED, SHORT)

For each displayed volume, a raster of its directions in its own frame (built once per volume, at the mesh rebuild):
the cells of `SphereGrid.mask(sec)` at `hold_grid_res_deg`, their unit vectors `d_vol` and solid angles `d_omega`.
Each refresh:

    d_ship = M(t)^T d_vol                     # M(t): ship -> volume frame at t (frames.sector_matrix with the nav at t)
    owner, w = face_of(d_ship)                # the face that scans it best, cos(theta)
    NOFACE  = owner < 0 or outside the scan-limit cone (scan_margin < 0) or outside the eps window
    MASKED  = blocked[owner](d_ship)          # ship-frame lookup raster per face, precomputed once
    ratio   = rho_plan(d) x h(theta) / h(theta_plan(d))   (capped at 1; rho_plan from the plan played)
    SHORT   = ratio < hold_short_frac

`theta_plan(d)` is the scan angle of the same volume direction at the plan's instant (`d_ship_plan = M(t_plan)^T d_vol`,
computed once per plan swap).

Measured cost (scratch timing, this machine, 13 December 2026; `face_of` plus the rotation on the volume's raster,
no mesh):

| raster | cap 45 deg | half-space cap 90 deg | full sphere |
|---|---|---|---|
| 1 deg (16 200 / 32 400 / 64 800 cells) | 3.1 ms | 1.5 ms | 3.1 ms |
| 2 deg (4 140 / 8 100 / 16 200 cells) | 0.3 ms | 0.4 ms | 0.8 ms |

The blockage lookup and the h(theta) ratio add a gather and a few vector operations: same order. At 2 deg, a mission
of 8 volumes stays under ~5 ms per refresh; at 2 refreshes per second (the rate the played RR already uses) this is
negligible in the display thread. It needs no engine data, only the attitude at t and the plan's rho (already in
`plan_result()`), so it also works paused and when scrubbing.

### 2.2 The engine part (LATE, SHED)

- `LATE` per volume: `played_rr()` p99 against `rr_target_s` is already computed and sent (`_Mirror.played`). Per
  direction: `_rev_last` gives the last search look per scan key; the key's pointing direction is known
  (`p_dir`, ship frame of the plan, turned by the Pointer). A per-volume "late share" = share of the volume's keys
  whose age exceeds `hold_late_factor x rr_target_s` costs one vector comparison per refresh (thousands of keys) in the
  engine process; per-direction placement on the raster needs a nearest-cell index per key, built once per plan swap.
- `SHED`: the face shedding level is sent (`thermal()`); which volumes it drops follows from their `search_priority`
  and face. The lost looks are counted per face only (`fastengine._emit`: `np.bincount(face[lost])`); counting them
  per sector index too (`s.p_sector[lk_p][lost]`, same line) is one extra `bincount`, sent as `lost_per_s` per volume.

Data path: the engine runs in its own process (`ui/common/radar_layer.py`); the per-volume figures (late share, lost
per second, shed flag) are a few numbers per volume, added to the `box` message. The per-direction raster stays in
the display process (2.1). Nothing in the engine's decisions changes: measuring only, like `live_load`.

### 2.3 Summary per volume

From the map: `unheld_share` = sum of `d_omega` over not-held cells / sum over the volume (solid-angle share
**[D]**, alternatives in section 6), the dominant cause, the worst range ratio over the held cells, the regime
(transient if the plan played predates the turn by more than `replan_attitude_deg`, planned otherwise, structural if
the cell was already not held in the mission prep's plan at t_nav).

### 2.4 Flicker

During a turn the boundary sweeps across cells; the `played_rr` p99 also moves. A small hysteresis per cell and per
volume (declare after `hold_on_s`, clear after `hold_off_s`) avoids blinking.

---

## 3. Display options

### Option A -- live range gauge (variant of the mission prep's RNG GAUGE)

The volume drawn as in the mission prep with "range gauge" on: green shell at the range held in each direction, red
where it falls short (`geometry.build_range_gauge`, `build_gauge_outline_km`). In the Player, `ratio_of` becomes a
`live_hold_ratio_function` built from the hold map of 2.1 (0 for NOFACE / MASKED, `ratio` for SHORT, optionally 0 for
LATE / SHED cells), with the same interface (`ratio_of(d, face=None, ignore_ground=False)`, `.eps_window`,
`.useful_of`, `.limb`, `.blind_of`) so the builder is reused untouched. `SimView` already has the switch
(`self.range_gauge`, set by `scene_view._on_gauge`) and the code path in `_draw_volumes` of `ui/common/sim_view.py` (lines ~6264-6330 on 14 December 2026).

- Pros: exactly the user's request; same visual language as the mission prep (users already read it); shows WHERE and
  HOW MUCH (range) in one image; walls show the shortfall in depth; zero new geometry code.
- Cons: a full mesh rebuild per change: measured 120-250 ms per volume at 1 deg, 22-56 ms at 2 deg (plus the VTK
  upload) -- too heavy per frame, so rebuilt in the background on a quantised change of the map (the existing
  background build of `_draw_volumes(collect=...)`), i.e. it lags the turn by a fraction of a second; the mesh cache
  key changes at every turn (cache churn); green/red replace the faces' colours (the responsibility zones are no
  longer visible); at x100 the turn may outpace the rebuild.

### Option B -- hold skin on the volume (cheap per-frame variant of A)

The volume's outer cap (the shell at its asked range, no walls) built once per mesh rebuild with, per cell, its
direction in the volume frame. Each refresh only a cell scalar array changes: `held` (transparent or faint green),
`short` (orange to red by the ratio), `not held` (red), `structural` (grey hatch, texture or stipple). The rest of the
volume (faces' colours, outline, labels) stays as today. Optionally the outline turns red / orange when the volume is
not held.

- Pros: per-frame cost is the map (2.1, < 1 ms per volume at 2 deg) plus a scalar upload (`mesh.cell_data[...] =`,
  `Modified()`), no geometry rebuild: follows the turn at x100; keeps the Player's style and the faces' colours;
  shows WHERE at a glance, the red patch growing as the ship turns.
- Cons: shows where, not how far (the range held is a colour, not a depth); the skin sits on the cap only, so a
  volume seen edge-on shows little; a new (small) mesh builder (the cap with per-cell directions: a subset of
  `build_range_gauge`'s requested shell, `_region` + `_cut`).

### Option C -- label badge

The volume label (already: `id R= RR=`, the plan's achieved line, `played RR ... (p99 ...)`) gets one more line in
red / orange when not held: `NOT HELD 35 % -- NO FACE` (dominant cause), `SHORT 0.78 R` (worst range ratio),
`LATE p99 3.1 s`, `SHED P5 (F2 heat)`, `TURNING -- re-plan pending` for the transient regime. The outline colour
follows (green / orange / red, as the mission prep's gauge outline already does from `achieved.ok`).

- Pros: almost free (`_place_volumes` already writes the label lines with `LABEL_OK` / `LABEL_NOK`); gives the figure
  and the cause, which no colour can; works with volumes hidden behind others.
- Cons: no geometry: does not say which part; labels can be switched off (`cb_volume_labels`) or crowd the view.

### Option D -- RADAR STATUS line and timeline event

A `VOLUMES` section in the RADAR STATUS panel (`ui/common/radar_status.py`): one row per volume, a split bar
(held / short / not held / structural) with the share and the cause tag, coloured with the panel's thresholds; and an
event mark on the timeline / an alert text at the first transition to "not held" (`S01 NOT HELD 35 % NO FACE at
T+412 s`), cleared when held again.

- Pros: a stable place where the operator looks for the radar's health; history (when it started); visible even with
  volumes hidden or the camera elsewhere; cheap.
- Cons: abstract (no direction); one more section in an already dense panel.

### Comparison

| | where | how far | cause | per-frame cost | follows x100 | new code |
|---|---|---|---|---|---|---|
| A live gauge | yes | yes (depth) | no | 20-250 ms per change (background) | lags | `ratio_of` only |
| B hold skin | yes | colour | no | < 1 ms per volume | yes | small cap builder |
| C label badge | no | figure | yes | ~0 | yes | label line |
| D status + event | no | figure | yes | ~0 | yes | panel rows, event |

---

## 4. Reuse of the existing gauge code

- `geometry.build_range_gauge(grid, sec, ratio_of, radius, normalise, played)`: reused as is for option A; its first
  half (`_region`, `sector_margin` cut = "the whole requested volume") is the cap of option B.
- `geometry.held_ratio_function`: the model for the live `ratio_of` (same attributes); the live one replaces the
  allocation's rho by the hold map and keeps `useful_of` (ground), `limb`, `blind_of`.
- `geometry._coverage_margin`, `scan_margin`, `optimizer.face_of`: the NOFACE test.
- `GAUGE_GREEN`, `GAUGE_RED` (`#3cb371`, `#d6453d`): the colours, so mission prep and play read alike.
- `SimView.range_gauge`, `_mesh_key`, `_mesh_cache`, `_vol_background`: the switch, cache and background build of A.
- `SimView._place_volumes` + `scene_view.LABEL_OK / LABEL_NOK`: the label line of C.
- `radar_status.py` `_Gauge` and split bars: the rows of D (removed 15 December 2026 with RADAR STATUS's TABLE view;
  today `radar_schematic.py`'s `_bar` and the tracker's split bar).

---

## 5. Recommendation

**C + D always, B as the default visual, A on demand.** C and D give the figure and the cause at no cost and keep
working when the camera looks elsewhere; B shows where, live, without rebuilding meshes, in the Player's style;
A (the full gauge with walls) stays a switch ("range gauge" in the Player too), rebuilt in the background, for a
detailed look paused or at low speed -- it is the exact mission-prep picture, now fed by the live hold.

Steps (each to be explained and agreed before coding; tests only on the user's call):

| Step | Purpose | Inputs | Outputs |
|---|---|---|---|
| H1 hold map | per volume and direction: held / NOFACE / MASKED / SHORT, range ratio; per volume the summary of 2.3 | mission sectors, nav at t, plan played (rho, t_plan), face scan limits, blockage raster, `hold_grid_res_deg` | `radar/rf/hold.py` (no GUI): `HoldMap.update(t, nav, plan)` -> cell codes, ratios, `unheld_share`, dominant cause, regime |
| H2 engine figures | LATE share and lost looks per volume, shed flag | `_rev_last`, scan keys, `p_sector` of lost looks, `thermal()` | per volume `{late_share, lost_per_s, shed}` in the `box` message (`player.py`, `fastengine._emit`, `radar_layer._Mirror`) |
| H3 label badge (C) | the cause and share on the volume | H1 + H2 summary | extra label line + outline colour in `_place_volumes` |
| H4 status + event (D) | the stable place and the history | H1 + H2 summary | `VOLUMES` rows in RADAR STATUS, event at transitions (timeline mark + alert text) |
| H5 hold skin (B) | where, live | H1 cell codes, the cap mesh per volume | cap built at the volume rebuild, cell scalars updated at each refresh |
| H6 live gauge (A) | the full picture on demand | H1 as `live_hold_ratio_function` | "range gauge" switch in the Player, background rebuild on a quantised change |
| H7 parameters | fast edits | section 6 | `radar_system.toml` (`tool.display.hold_*`, `tool.loop.hold_*`) |

H1 and H3 alone already answer the question in a minimal form (MVP); H5 is the visual answer; H6 is the variant of
the gauges asked for.

---

## 6. Variables to set (proposals [D])

| Variable | Meaning | Proposal [D] |
|---|---|---|
| `tool.display.hold_grid_res_deg` | raster of the hold map and of the skin | 2 deg (0.3-0.8 ms per volume) |
| `tool.display.hold_refresh_s` | wall time between two refreshes of the map | 0.5 s (as the played RR) |
| `tool.display.hold_short_frac` | a direction is SHORT below this share of the asked range | 0.95 |
| `tool.display.hold_late_factor` | a scan position is LATE when its last look is older than this x `rr_target_s` | 1.5 |
| `tool.display.hold_minor_share` | volume flagged "not held" above this unheld share (below: edge slivers ignored) | 2 % |
| `tool.display.hold_lost_share` | volume flagged "lost" (red, not orange) above this unheld share | 50 % |
| `tool.display.hold_on_s` / `hold_off_s` | hysteresis: declared after / cleared after (scenario time) | 1.0 s / 2.0 s |
| share weighting | how the unheld share is counted | solid angle (alternative: volume, d_omega x R^3) |
| regime colours | transient (re-plan pending) / planned / structural | orange / red / grey hatch |
| `LATE` and `SHED` in the skin | whether engine causes colour cells or only the badge | badge only (they are per volume, not per direction, until H2's per-key placement is worth it) |
| skin opacity | the hold skin over the volume | 0.35 |
| alert | event mark + alert text at transition; no sound | yes |
| structural baseline | what counts as structural | not held in the plan of t_nav at the same volume direction |
