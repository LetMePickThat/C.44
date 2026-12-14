# Track continuity through manoeuvres: study (13 December 2026)

Study asked by the user on 13 December 2026: *a processing that avoids creating several false tracks at each
manoeuvre of a target, using only data that come from the radar, in accordance with the truth / radar separation.*
It follows the open point of `Tracking_domain_specification.md` section 7.6 and the next-session reminder of
13 December ("track multiplication, coexisting duplicates, T0 number jump losing identity and classes").

No code of the application was changed for this study (sections 1-8); step TM-1 was then coded (section 9). The
measurements were made with scratch scripts that instrument the tracker from outside (monkeypatch) and compare the
tracks with Truth **for the measurement only**; Truth never enters the radar. Every value proposed below is marked **[D]** for the user's decision.

---

## 0. Summary

- **Reproduced.** On `TEST_MOON_KKV_ATTACK`, OBJ-1's burn (158.6 to 168.6 s, 83 m/s², 8.5 g) turns one track into four: T0 is
  kept, T1 (163 s), T2 (166 s) and T3 (172 s) are opened on the same object, T0, T1 and T2 are lost between 172 and
  179 s, and T3 carries on: the object's number jumps from T0 to T3 and the CMS starts its classification again.
  On `TEST_MOON_KKV_MANOEUVRE` the same burn loses T0 outright (OBJ-1 untracked for 125 s), and a duplicate (T1, T2) born at
  319 s on a non-manoeuvring OBJ-1 stays held side by side **for 231 s, to the end of the run**: nothing merges it.
- **Cause (one chain).** The gates are sized for a target that does not manoeuvre, and they are extremely narrow in
  range: the S range cell is 1.5 m, the association range gate is max(3 sigma, 2 cells) = 3 m to a few hundred
  metres, the Ku update's gate is on range only, 12 to 450 m. A burn of 83 m/s² moves the target 3.2 km in one L2 Ku
  period (8.8 s). The Ku look still sees the target **inside its beam** (0.1 to 0.6 beamwidth off) but rejects the
  echo because its range is 2 to 4 gates off; the S detections of the same object fall out of the track's range gate,
  are confirmed again and **open new tracks**; the old track coasts in a straight line, misses 3 times and is lost.
  Nothing re-offers a confirmed plot to a nearby track, and nothing merges two tracks on one object.
- **Not the cause.** The navigation (perfect in the simulator, 0.0007 deg per axis with errors) and the attitude
  turns of the ownship (no loss measured) are not the cause; the ownship's own burn (250 to 256 s, 65 m/s²) and its
  turns do raise the innovations (NIS up to 156 against 11.3 at 99 %) and are a latent risk (section 3.5).
  The 5 KKVs, when finally detected (423 s on, ballistic, 0.4 to 3 km apart, inside one S beam), give one more loss
  and re-opening: a closely-spaced-objects effect, not a manoeuvre.
- **Prototype measured (scratch).** Gates widened by a manoeuvre envelope (0.5 a dt², a = the radar's KKV class
  10 g), the same on the Ku update's range gate, and a covariance inflation when the normalised innovation passes
  the 99 % chi-square: on `TEST_MOON_KKV_ATTACK`, **OBJ-1 keeps T0 through the burn, 0 Ku miss in the whole run, 6 openings
  instead of 10 (one per object), no number jump**; on `TEST_MOON_KKV_MANOEUVRE` T0 is kept the whole run (target burn,
  4 ownship turns, ownship burn), 6 openings instead of 10, no held duplicate. Without the association gate the
  losses only turn into held duplicates (387 s); the duplicate merge alone brings them back to the older number
  within 3 to 9 s, classes kept, no KKV pair merged (section 5).
- **Recommendation (MVP, section 6):** M1 manoeuvre gate (association and Ku update), M2 manoeuvre detection on the
  NIS with covariance inflation, M3 re-offer of a confirmed plot to the tracks before opening, M4 duplicate merge
  keeping the older number, its identity and classes. Then M5 ownship compensation (lever arm, own acceleration),
  then IMM if the measurement asks for it.

---

## 1. Question and constraints

- **Radar data only.** The processing may use what the radar measures (plots, Ku updates, RCS, the innovations of
  its own filter), what the ship knows of itself (navigation: attitude, rate, position, velocity, the apertures' lever
  arm), the CMS's answers (levels, probable classes; they are built from radar data) and the class library
  (`[targets.*]`: maximum accelerations of the classes). Truth is used only by the scratch scoring.
- **Radar never identifies** (`radar-no-identity`): a class used to size a gate is the CMS's probable class or the
  sizing class of the volume, never Truth's class.
- **Real separations exist.** At 230 s OBJ-1 really releases 5 KKVs (Truth: "5 x OBJ-1/KKV appears"): new tracks are
  then legitimate and must not be merged into the mother while their kinematics diverge.
- **Budget.** Real-time play x100 (`realtime-vision`): the tracker runs in Python inside the engine's step; each
  option is costed per update and per CMS cycle.

---

## 2. The chain as coded (13 December 2026, `7e7f5c1` and later)

| Step | Where | What matters for manoeuvres |
|---|---|---|
| Opening | `radar/loop/confirm.py` `judge_stage` -> `track.TrackManager.open` | every confirmed plot opens a track; no check against the live tracks (only the "known plot" memory, `_is_known`, at detection time) |
| Filter | `track._predict`, `_update_pos`, `_update_vr` | constant velocity, 6 states, inertial axes **centred on the ship**, white acceleration noise of the volume's sizing class (`trackmodel.manoeuvre`: GENERIC 1 g -> sigma 5.66 m/s² per axis, KKV 10 g -> 56.6 m/s²); no manoeuvre model, no adaptive noise |
| S association | `track.associate` | gate: angle max(3 sigma, 1 S beamwidth), **range max(3 sigma, 2 S cells)**; S cell = 0.15 / bandwidth = **1.5 m** in both test missions; nearest neighbour |
| Ku update | `track._task`, `judge` | one beam at the predicted direction (the confirmation's cluster when sigma > 0.25 Ku beamwidth); an echo is taken **only if its range is within max(3 sigma, 2 Ku cells) of the prediction**: the gate is on range only |
| Miss / loss | `judge`, `_cms` | one retry at the next cycle, lost after 3 consecutive misses or angular sigma > 2 beamwidths |
| Known plots | `confirm._is_known` | a detection near a confirmed plot (for 2 revisits) or a pending confirmation is not confirmed again |
| Merge / split | none | F12: out of version 1 |
| Level, classes | `cms/cms.py` | the CMS's memory (manoeuvre flag, low-threat timer, separation cue, classes) is **keyed by track number**: a new number restarts it; a duplicate born within 5 km and 10 s of a track raises a **separation cue on both** (G3) |
| Frame | `confirm.rot` (navigation), `truth/oracle.py` | measured direction converted to inertial with the navigation's attitude (perfect without nav errors); the ranges are measured from the **apertures, 59 m from the centre of gravity** along the ship's Z (`truth/geometry.ARRAY_KM`), the track is "centred on the ship" without lever-arm correction; the ownship's acceleration is not in the prediction |

Tracking periods by level (`[threat.level_*]`): L0 20 s ... L2 8.81 s, L3 3.88 s, L5 2.58 s, L7 1.13 s, L9 0.5 s,
L10 0.1 s. OBJ-1 is held at **L2 in active Ku** (outside the S volumes that could hold it in TWS), so its Ku updates
are 8.8 s apart: the longest blind interval of any Ku track.

---

## 3. Measurements

### 3.1 Method

- Scripts: `C:/Users/MAIN_PC/AppData/Local/Temp/claude/s/668164462454/scratchpad/trkman/run_trk.py` (run and
  instrumentation), `analyse.py` (scoring), `proto.py` (prototype options of section 5), `kkvsep.py` (Truth
  geometry). The loop is `sim.radar_run.run`'s, without writing the journals, on copies of the work files.
- `TEST_MOON_KKV_ATTACK` (no current mission plans: "parameters changed") and `TEST_MOON_KKV_MANOEUVRE` (none) were played on the
  **RULES LIGHT plan of t = 0 without re-planning** (`replan_period_s` forced to 0 in the scratch run): with the
  re-planning on, each LIGHT re-plan took several minutes on the shared PC. The tracker does not depend on the plan
  except through the volumes' revisits and the Ku waveform; the S volumes in the ship frame are tested in the plan's
  frame (known limit of F12).
- Scoring with Truth (scratch only): each track assigned to its nearest true object every 0.5 s (20 km at most);
  "duplicate" = two tracks or more on one object; "gate miss" = an S detection of an object not associated though a
  live track sits on that object; Ku misses explained by the true range offset (in gates) and angle (in beamwidths).

### 3.2 TEST_MOON_KKV_ATTACK: OBJ-1's burn (the user's case)

Truth: OBJ-1 at 1830 to 1800 km, burn 158.6 to 168.6 s at 82.3 m/s² (8.4 g). The track T0 (sizing class GENERIC,
sigma 5.66 m/s²) is at L2, Ku, period 8.81 s.

| t (s) | Event | Measure |
|---|---|---|
| 163.05 | S detection of OBJ-1 not associated to T0 | range offset 87 m, gate 69 m (1.26 gates); angle 0.02 of the gate |
| 163.08 | **T1 opened** on OBJ-1 | T0 1.3 km away, 0 miss |
| 163.20 / .22 | T0's Ku update and retry miss | OBJ-1 0.10 beamwidth off the beam axis, **range 1.97 gates off** (gate 74 m) |
| 166.05 | S detection not associated to T0 nor T1 | 2.2 and 2.0 gates in range |
| 166.10 | **T2 opened** | three tracks on OBJ-1 |
| 167.18 / .20 | T1's Ku update and retry miss | 0.33 beamwidth off, 2.98 gates in range |
| 170.20 / .22 | T2's update and retry miss | 0.59 beamwidth off, 3.6 gates in range |
| 172.04 | **T0 lost** (3 misses) | 0.63 beamwidth off, 3.9 gates in range (gate 448 m): in the beam, refused on range |
| 172.05 / .08 | S detection not associated (T1 3.0 gates, T2 2.7 gates); **T3 opened** | |
| 175.00 | T1 lost (angular uncertainty) | 12.5 km off |
| 179.05 | T2 lost (3 misses) | 20.6 km off, 2.1 beamwidths |
| 179 -> 550 | T3 alone on OBJ-1 | the CMS gives it L2, SHIP 0.96 again (from 173.1 s) |

Counts: 4 tracks opened for one object, 3 lost, number jump T0 -> T3, 15.5 s with two or three tracks on OBJ-1.
Every Ku miss of the run (8 before the KKVs) happened with the target **inside the beam** (0.1 to 0.63 beamwidth)
and outside the range gate; S gate misses: 3, all on range (angle 0.01 to 0.18 of the gate).

### 3.3 TEST_MOON_KKV_MANOEUVRE

Same OBJ-1 burn; the ownship turns at 60, 150, 225 and 300 s (10 deg/s) and burns at 250 s.

- T0 lost at 180.9 s after misses at 172.04 / 172.06 / 180.88 (range 4.1 then 3.6 gates off, angle 0.62 then 1.27
  beamwidth): **no S detection of OBJ-1 fell in that interval**, so no duplicate, but OBJ-1 then stays **untracked
  125 s** (re-detected at 306 s): the track loss alone costs the object.
- **Duplicate held to the end.** T1 opened at 306.1 s; at 319.05 s an S detection of OBJ-1 (no manoeuvre) is
  12 m off T1's prediction in range against a **3 m gate** (T1 had just been updated in Ku: range sigma about 1 m),
  angle 0.11 of the gate: T2 opened, 4.3 km from T1. T1 and T2 then coexist **231 s** on OBJ-1 (0.7 to 1.2 km
  from it, both L2 Ku, both SHIP 0.96) to the end of the run: nothing compares two tracks.
- KKVs (detected from 429 s): 7 openings for 5 objects, 2 losses (T3, T5), 16 s of duplicates; at 547 s the KKVs reach
  the ship and their 5 tracks end.

### 3.4 The KKV group (both runs, 423 to 450 s)

Truth (`kkvsep.py`): after their motors (231 to 243 s, 25 g) the KKVs coast; from 423 s on they are **ballistic**
(0.7 to 0.9 m/s², gravity), 0.38 to 3 km apart, at 600 to 480 km: all five inside one S beam (1.52 deg = 14 km) and
inside one or two Ku beams (0.316 deg = 3 km). `TEST_MOON_KKV_ATTACK`: 6 openings for 5 objects, 1 loss (T5, 6 km off after 9.5 s,
2.1 beamwidths) and its re-opening (T8); the nearest-object assignment flips between neighbours. This is the
**closely-spaced-objects** problem (an S plot of a neighbour within the angular floor of one beamwidth, a track's
transverse velocity not yet settled), not a manoeuvre; the options of section 4 do not make it worse, and the
prototype removed it in this run (section 5), but it needs its own check (section 7, test T8).

Not reproduced: the KKV launch itself (230 s, 1650 km). With the t = 0 LIGHT plan the KKVs are not detected before
423 s (small RCS at 1650 km: about (500 / 1650)^4 = 1/120 of the S01 volume's sizing SNR). The user's screenshot
labels (`NE0002 L2 KU SHIP 0.96`) are those of OBJ-1's own duplicates (L2, Ku, SHIP 0.96), as measured here.

### 3.5 The ownship

| Effect | Size | Measured |
|---|---|---|
| Attitude knowledge | perfect in the simulator (`truth.engine.Navigation`, nav_errors off); 0.00069 deg per axis with errors (`repoint.axis_sigma_deg`) | no effect |
| Turns at 10 deg/s | the apertures move about the centre of gravity: lever arm 59 m, up to 118 m of range change over a half turn; the S/Ku bias (0.5 mrad per axis, in face axes) turns with the ship: up to 1.4 km of apparent shift at 2000 km | Ku NIS 44 at the 60 s turn, 10.8 / 7.7 after it (99 % = 11.3); no loss in these runs (the only track then was 2000 km away, its gate hundreds of metres) |
| Own burn 250 to 256 s, 65 m/s² | in axes centred on the ship every track sees -65 m/s² | `TEST_MOON_KKV_ATTACK`: Ku NIS 20 then 156, S NIS p95 71; T3 survived (its 8.8 s gate had grown); a track updated each 0.5 to 1 s (L7-L9) with a range gate of 12 m would not |

### 3.6 Innovation statistics

- Range innovations (MANOEUVRE): S median 0.08 to 3.6 m, p95 0.8 to 11 m; Ku median 0.1 to 18 m, p95 1.6 to 28 m.
  The range is known to the metre: a gate of a few metres is right for a target that does not manoeuvre, and
  wrong by 2 to 3 orders of magnitude for one that does.
- Transverse innovations are hundreds of metres to km (angle error x range): the angular gate (floor of one S
  beamwidth) is not the binding one. **Every association failure measured is a range failure.**
- Without manoeuvre the NIS is consistent (median 1 to 2 for 3 degrees of freedom, under 1 % above the 99 %
  quantile); during OBJ-1's burn and the ownship's burn it jumps to 20 to 1300: a manoeuvre detector on the NIS
  has a clean signal.

### 3.7 Cause chain

1. A manoeuvre (or the ownship's own acceleration) is far above the filter's process noise (83 m/s² against
   sigma 5.66 m/s²) and lasts longer than an update period.
2. The prediction keeps a straight line; its range error grows as 0.5 a dt² (3.2 km in 8.8 s) while the gates grow
   only with the CV noise (69 to 450 m).
3. The Ku update finds the target in its beam but out of its range gate: **miss**, then retry (0.02 s later, the
   same answer), then a period later the same: **track lost** after 3 misses, or by angular uncertainty.
4. Meanwhile each S detection of the object falls out of every range gate: the confirmation chain confirms it
   (a real object) and **opens a new track** with the measured radial velocity and a zero-mean transverse velocity
   (each new track's velocity vector points elsewhere: the user's fan); this new track meets the same manoeuvre and
   may die the same way (T1, T2), or survive (T3).
5. When two tracks survive on one object (MANOEUVRE T1 / T2) nothing compares them: a **held duplicate**; the CMS,
   keyed by number, raises a separation cue on both and classifies them separately.
6. When the original dies, the survivor carries a **new number**: the CMS's memory (classes, manoeuvre flag,
   operator identity) restarts from zero.

---

## 4. Options (radar data only)

Each option: principle, what it fixes in the measured cases, cost, risks, parameters [D], tests. Costs: the Python
Kalman update of `track.py` measures 53 microseconds (predict + position update, this PC); the CMS cycle is 1 s; the real-time budget at x100
is 10 ms of wall time per scenario second for the whole radar.

### M1. Manoeuvre gate (association and Ku update)

- **Principle.** Every gate adds the distance a target of plausible acceleration a_g can have deviated since the
  track's last update: e(dt) = 0.5 a_g dt², in range (km) and across (e / r radians). S association: range gate =
  max(3 sigma, 2 cells) + e, angular gate = max(3 sigma, 1 beamwidth) + e / r. Ku update: the range gate of the
  echoes = max(3 sigma, 2 Ku cells) + e; when e / r exceeds a share of the Ku beamwidth, the update is sent as the
  confirmation's cluster (the existing `cluster` path) so that the beam still covers the deviation.
- **a_g (radar data only).** Three ways: (a) one constant, the largest acceleration of the class library that the
  radar meets (the KKV class, 98 m/s², 10 g); (b) per track, the largest a_max among the classes the CMS gives a
  probability above a floor (a track "SHIP 0.96" would then get 1 g, which would **not** have covered OBJ-1's 8.4 g:
  the class library's SHIP a_max is a mean, not a bound); (c) adaptive, 0 until a manoeuvre is detected (M2), then
  a_g. Proposed: **(a) for the MVP**, the gate is cheap and the range resolution separates objects anyway.
- **Fixes.** All 8 Ku misses of OBJ-1 in `TEST_MOON_KKV_ATTACK` (target 2 to 4 gates off in range, inside the beam) and the 3 S
  gate misses that opened T1, T2, T3; in MANOEUVRE the T0 loss (4.1 gates at 172 s) and the T2 duplicate (12 m
  against 3 m).
- **Cost.** One multiply per gate test: nil.
- **Risks.** A wider range gate can take the echo of a neighbour (CSO) or a false alarm: with a_g = 10 g the extra
  range gate is 0.5 x 98 x dt²: 1.2 m at 0.1 s, 49 m at 1 s, 3.8 km at 8.8 s. For a slow-revisit track (L0-L2) the
  gate becomes kilometres: nearest neighbour then picks the closest, and two objects closer than that share their
  plots. False alarms per Ku look grow with the gate (Pfa per cell x gate / cell): 3.8 km / 0.02 m cells is large;
  mitigation: inside the widened part, accept only an echo whose SNR passes the confirmation threshold (it already
  does: `z > thr1`), and prefer the echo closest in normalised distance. Bound the gate by a_g x min(dt, T_max).
- **Parameters [D].** `tool.loop.track_gate_accel_mps2` = 98.07 (10 g); `tool.loop.track_gate_dt_max_s` = 10 s
  (the envelope stops growing; beyond, the track is re-acquired by M3); `tool.loop.track_cluster_env_hpbw` = 0.25
  (the envelope across, in Ku beamwidths, that sends the cluster).
- **Tests.** `test_track_held_through_8g_burn` (synthetic target, 80 m/s² for 10 s, L2 period: one track, no loss,
  no new opening); `test_manoeuvre_gate_bounded` (gate value at dt = 0.1, 1, 8.8, 20 s); scenario check TEST_MOON_KKV_ATTACK
  158-180 s (one track on OBJ-1, number kept).

### M2. Manoeuvre detection on the innovations, covariance inflation (adaptive process noise)

- **Principle.** The filter already stores each update's normalised innovation (G1, `tr.nis`). When one update's NIS
  passes the chi-square quantile p_det for its degrees of freedom (or the sum over a short window does: the existing
  `manoeuvre_ratio`), the track is declared manoeuvring: before redoing the update, the covariance is inflated by the
  envelope of M1 (position (0.5 a_g dt²)², velocity (a_g dt)², dt since the last update), so that the measurement
  pulls the state onto the new trajectory instead of being half-trusted; the track's process noise is raised to
  a_g / sqrt(3) for a hold time, then falls back to its class value (fading memory). The manoeuvre flag is a radar
  measure sent to the CMS (it already reads `manoeuvre_z`).
- **Fixes.** The filter lag after the first hit in a manoeuvre: without it, a re-acquired track keeps the old
  velocity and misses the next update again (T1, T2 in TEST_MOON_KKV_ATTACK). In the prototype the inflation fired 27 times in
  the run (OBJ-1's burn, the ownship's burn, KKV track starts).
- **Cost.** One 3 x 3 solve already done (the NIS); the inflation is an addition: nil.
- **Risks.** A false alarm or a neighbour's plot passing the test inflates the covariance and lets the next plot pull
  the track away (CSO): require the plot to be inside the M1 gate first; one inflation per update at most.
- **Parameters [D].** `tool.loop.track_manoeuvre_p` = 0.99 (the per-update test; the existing `char_nis_p` = 0.99 is
  the window test); `tool.loop.track_manoeuvre_hold_s` = 5 s (raised noise kept that long after the last detection);
  the raised noise sigma = `track_gate_accel_mps2` / sqrt(3).
- **Tests.** `test_nis_detects_burn` (NIS above the quantile within one update of the burn start, under 1 % false
  detections on a constant velocity over 120 s); `test_inflation_recovers_velocity` (velocity error after the burn
  within 3 sigma within 3 updates).

### M3. Re-offer before opening (initiation suppression near a track)

- **Principle.** A confirmed plot is first offered to the live tracks: if it falls inside a track's M1 gate
  (computed at the plot's instant), it **updates that track** (and resets its misses) instead of opening a new one; a
  track that has just missed is offered first. The same test is applied at detection time (`associate`) with the
  extended gate, so most of these plots never start a confirmation. Variant: delayed initiation (M of N: a track is
  opened only after 2 confirmations of the same object), rejected for the MVP because it delays real new objects
  and the user's requirement is that a real object is almost never left without a track (`p_track_fail_max`).
- **Fixes.** The openings of T1, T2, T3 (TEST_MOON_KKV_ATTACK) and T2 (MANOEUVRE) if the gate test failed at detection time but
  the track has since been re-acquired, or when a confirmation outlives the track's miss sequence. In the prototype it
  never fired: M1 had already associated those plots at detection time; it stays as the safety net for the cases M1
  misses (a gate shorter than the true deviation, a confirmation decided after the track's re-acquisition).
- **Cost.** One gate test per live track per confirmed plot (a few per second): nil.
- **Risks.** **A real separation** (the KKV launch): the children's first plots are within metres of the mother and
  inside its gate. With M3 alone the first child plot would update the mother instead of opening a child. Rule:
  the re-offer goes to the nearest track whose gate holds the plot **only if that track has no update of its own in
  the same scan**; when the mother has been updated within the last `track_split_window_s` by another plot of
  the same scan (two plots resolved in range in one look: the radar sees two objects), the second plot opens a
  child (section M6).
- **Parameters [D].** none new (M1's gate); `tool.loop.track_split_window_s` = 0.5 s.
- **Tests.** `test_confirmed_plot_near_track_updates_it` (no new track); `test_two_resolved_plots_open_a_child`
  (a mother and a child resolved in range in one look: two tracks).

### M4. Duplicate merge (track-to-track association)

- **Principle.** Every CMS cycle (1 s), each pair of live tracks closer than a coarse prefilter (range difference
  under the sum of their M1 gates and angle under one S beamwidth) is tested on the full state: d = x_a - x_b,
  m = d^T (P_a + P_b)^-1 d against the chi-square 6-dof quantile p_merge. A pair under the threshold for N_merge
  consecutive cycles is one object: the **older track is kept** (its number, its level, the CMS's identity and
  classes, the operator's work), it takes the younger's measures of the last cycle (one update with the younger's
  state as a measure is enough), the younger is dropped with the reason "merged into Tn" (a journal event, shown in
  the Player). The CMS is told (the younger's memory dropped, no separation cue for a merged pair).
- **Fixes.** The MANOEUVRE T1 / T2 duplicate held 231 s; any residual duplicate of M1-M3; the CMS's spurious
  separation cue on duplicates.
- **Cost.** With the prefilter, pairs are only near tracks: O(n log n) sort by range + a few 6 x 6 solves per
  cycle. Without prefilter, n = 1350 tracks (S01's peak) gives 900 000 pairs per second: the prefilter is
  mandatory (range-sorted sweep).
- **Risks.** **Merging two real objects**: two KKVs 400 m apart flying parallel have nearly the same velocity; their
  position difference against their covariances decides. With Ku accuracy (range sigma about 1 m, angle about 15 m
  at 500 km) two objects 400 m apart are hundreds of sigmas apart: not merged. The risk is real only for tracks with
  large covariances (new tracks, slow S-only tracks); rule: never merge a pair whose two tracks were updated by two
  **different plots of the same look** (the radar resolved them), and never merge a mother and child during
  `track_split_window_s` x 20 after the split (M6).
- **Parameters [D].** `tool.loop.track_merge_p` = 0.999 (chi-square 6 dof, 22.5); `tool.loop.track_merge_cycles` = 3
  (3 s of agreement); keep = the older track (smallest number), the younger's identity kept only if the older's is
  pending.
- **Tests.** `test_duplicate_tracks_merge_keep_older` (two tracks opened on one target 4 km apart: one left after
  3 s, the older number, its classes); `test_parallel_objects_not_merged` (two targets 400 m apart, same velocity,
  both resolved: two tracks for 120 s); `test_merge_event_in_journal`.

### M5. Ownship compensation (navigation only)

- **Principle.** The ship knows its own state: (a) **lever arm**: the measured range and direction are from the
  apertures (59 m from the centre of gravity); convert each measure to the centre of gravity with the navigation's
  attitude before the update (and the prediction back to the aperture for the Ku gate); (b) **own acceleration**:
  predict the relative state with the ship's own acceleration removed: x_rel(t + dt) = F x_rel(t) - 0.5 a_ship dt²
  (position), - a_ship dt (velocity), a_ship from the navigation (the difference of its velocities, or the
  propulsion's commanded thrust); equivalently keep the target state in the central body's inertial frame (ship
  position from the navigation + relative measure) with a central-gravity model, which also removes the
  differential gravity (about 0.5 m/s² per 1000 km of separation in lunar orbit).
- **Fixes.** The NIS jumps at the ownship's burn (156) and turns (44); it protects the fast tracks (L7-L10, gates of
  10 m) during an own manoeuvre, which the runs did not stress (no fast track at 250 s).
- **Cost.** One 3-vector per update: nil. Needs the navigation's acceleration (or two velocities) in the engine's
  inputs: available (`inputs.nav`, `nav_many`: r, v).
- **Risks.** With navigation errors on (`nav_errors`), the navigation's own errors enter the tracks: tiny (velocity
  sigma of the nav) against the measures.
- **Parameters [D].** none (physics); option on / off `tool.loop.track_own_motion` = true.
- **Tests.** `test_own_burn_keeps_fast_track` (a track at L9 held through a 65 m/s² own burn of 6 s without loss,
  NIS under the 99 % quantile in 95 % of the updates); `test_lever_arm_turn` (a 180 deg turn at 10 deg/s, range
  innovation under 3 sigma).

### M6. Split handling for real separations

- **Principle.** A parent track and its children: a plot resolved from the parent in the same look (range
  difference above 2 cells) opens a child carrying a link to its parent (`parent` = the parent's number, shown as
  `T7.1`, `T7.2` or as a separate number with the link, [D]); the children inherit the parent's level and the CMS's
  "separation" cue (already G3), not its identity class (a KKV is not a SHIP); M4 is disabled between parent and
  children while their kinematics diverge (the pair's NIS above the merge threshold at least once in the window).
- **Fixes.** Keeps the KKV launch's real tracks (5 children) while M1-M4 remove the false ones; gives the operator
  the family (whose ship fired).
- **Cost.** A field and a test: nil.
- **Risks.** A duplicate born by a manoeuvre would be called a child: the difference is that a duplicate never
  appears **in the same look** as its parent (it replaces it), a child does. Measurement needed on the KKV launch,
  which this study could not reproduce (section 3.4).
- **Parameters [D].** `tool.loop.track_split_window_s` = 0.5 s; child numbering: new numbers + parent link.
- **Tests.** `test_launch_opens_children_not_duplicates` (one parent, 5 children resolved in range, 6 tracks after
  10 s, parent number kept); scenario check TEST_MOON_KKV_ATTACK 230-260 s with a plan that detects the KKVs.

### M7. IMM (CV / CA / CT, or CV with two noise levels)

- **Principle.** Two or three filters per track (constant velocity with class noise; constant velocity with
  manoeuvre noise a_g / sqrt(3), or constant acceleration), mixed by mode probabilities from their likelihoods
  (Markov switching 0.95 / 0.05 per second, [D]). The mode probability is itself a radar measure for the CMS.
- **Fixes.** The same cases as M1 + M2, more smoothly (no hard threshold), and a better velocity estimate during
  long burns (CA mode estimates the acceleration: a KKV's 25 g motor, a ship's 8 g burn).
- **Cost.** 2 to 3 times the update (110 to 160 microseconds in Python), plus mixing; with 1350 tracks and the L9
  period, about 2700 updates per second: 0.2 to 0.5 s of CPU per scenario second, **too much for x100 in Python**
  (10 ms per scenario second for everything); numba or vectorised filters would be needed (the "vectorised:
  microseconds per update" of F3).
- **Risks.** Tuning (transition probabilities, mode noises); without M1's gate the IMM still loses the target if the
  gate uses the mixed covariance before the manoeuvre mode has gained weight: IMM is an improvement **on top of** M1.
- **Parameters [D].** modes CV(class) + CV(a_g / sqrt(3)); transitions p_stay = 0.95 per second; gate on the
  manoeuvre mode's covariance.
- **Tests.** `test_imm_mode_probability_follows_burn`; comparison of position error through the burn against M1 + M2.

### Options considered and set aside

- **Singer model per class** (the plan's `trackmodel.singer`): the right model for the plan's accuracy, but with the
  class's a_max (1 g for SHIP) it does not cover 8.4 g; it is M2 with a fixed noise.
- **Gate widening by the sizing class only**: the volume's class (GENERIC, 1 g) is not an upper bound of what flies
  in it (OBJ-1 is a SHIP of the library at 1 g, it burned at 8.4 g).
- **Multiple-hypothesis tracking (MHT, JPDA)**: the right answer to the KKV clusters (CSO), costly and out of the MVP
  (F12); revisit if the KKV launch check (M6) shows mis-associations within the group.
- **Hand-over of identity from a lost track to its successor** (section 7.6 of the tracking specification): with M1-M4
  the number no longer jumps in the measured cases; a remaining loss followed by a new track within the lost track's
  gate within a few seconds could still inherit its number (M3's re-offer covers it while the lost track's
  prediction is kept for `track_gate_dt_max_s` as a "coasting" track, not drawn, not costing Ku time) [D].

---

## 5. Prototype measurement (scratch, not in the application)

`proto.py` installs, on top of the coded tracker: A = M1 on the S association, B = M1 on the Ku update's range
gate, C = M2 (per-update NIS test at 99 %, covariance inflated by the envelope), D = M3 (re-offer of a confirmed plot),
E = M4 (merge, chi-square 6 dof 99.9 %, 3 cycles, keep the older). a_g = 98.07 m/s² (10 g). Same seed, same plan as
section 3.

| Run | Openings | Lost (not at the end) | Tracks on OBJ-1 during its burn | OBJ-1 number | Ku misses | Duplicate time | Inflations / re-offers / merges |
|---|---|---|---|---|---|---|---|
| TEST_MOON_KKV_ATTACK, as coded | 10 | 4 (T0, T1, T2, T5) | 4 (T0 -> T3) | jumps T0 -> T3 | 13 | 21 s | - |
| TEST_MOON_KKV_ATTACK, ABCDE | **6** (1 OBJ-1 + 5 KKVs) | **0** | **1** | **T0 kept** | **0** | 6.5 s (nearest-object flips in the KKV group, one track per KKV) | 27 / 0 / 0 |
| TEST_MOON_KKV_ATTACK, BC (Ku gate + inflation, no association gate) | 10 | 1 (T9, KKV group) | 4, **all kept** | T0 kept, T1-T3 beside it | 0 | **432 s** (387 s on OBJ-1, to the end) | 27 / - / - |
| TEST_MOON_KKV_ATTACK, BCE (BC + merge) | 9 | 0 | 4 for 3 to 9 s, then 1 | **T0 kept** (T1 -> T0 at 166 s, T3 -> T2 at 174 s, T2 -> T0 at 175 s) | 0 | 18 s (11 s on OBJ-1) | 15 / - / 3 |
| TEST_MOON_KKV_MANOEUVRE, as coded | 10 | 3 (T0, T3, T5) | T0 lost, OBJ-1 untracked 125 s | T0 -> T1, then T1 + T2 held 231 s | 10 | 247 s | - |
| TEST_MOON_KKV_MANOEUVRE, ABCDE | **6** (1 OBJ-1 + 5 KKVs) | **0** | **1** (through the target's burn, the ownship's 4 turns and its burn) | **T0 kept the whole run** | 3 (1 at 30.9 s, recovered; 2 at the KKVs' arrival, 531.8 s) | 14 s (KKV group) | 21 / 0 / 0 |

Readings:

- **M1 on the association is the key part.** Without it (BC), the Ku updates no longer miss, so the old track
  survives, but the S plots still open T1, T2, T3, which survive too: losses turn into **held duplicates** (387 s on
  OBJ-1). With it (ABCDE) those plots update T0 at detection time and nothing is opened.
- **M4 works as a net.** With BC + merge, the three duplicates are merged into the older tracks within 3 to 9 s, T0
  keeps its number and the CMS's classes (SHIP 0.96 every second from 160 to 178 s, no restart), and no KKV pair was
  merged (5 KKV tracks for 5 KKVs, 0.38 to 3 km apart, to the end).
- **M3 never fired** in these runs (M1 had already associated the plots); it stays the safety net for what M1 misses.
- The KKV group (closely spaced, ballistic) gives 5 tracks for 5 objects in the three prototype runs, against one loss
  and re-opening as coded; some seconds of nearest-object flips remain (scoring artefact of objects 400 m apart, and
  real swaps that only an assignment-level method would settle: TM-3, CSO).
- Costs measured: one predict + position update of `track.py` = **53 microseconds** (Python, this PC); one pair test of
  M4 = **4 microseconds**. The prototype runs took 183 to 316 s of wall time for 550 s of scenario, the same as the
  coded tracker (230 to 313 s): no measurable cost.
- Limits: one seed, one plan (RULES LIGHT of t = 0, no re-planning), the KKV launch not detected in these runs.

---

## 6. Recommendation and staged plan

**MVP (the smallest set that removes the measured duplicates), one step "TM-1":**

1. **M1 manoeuvre gate**, constant a_g = the radar's KKV class (10 g), on the S association and on the Ku update's
   range gate, bounded at `track_gate_dt_max_s`, the cluster sent when the envelope passes a quarter of a Ku beam.
2. **M2 manoeuvre detection** on each update's NIS with covariance inflation and a fading raised noise; the flag goes
   to the CMS (it already reads `manoeuvre_z`).
3. **M4 duplicate merge** (prefiltered, 3 cycles, keep the older number with its identity and classes; journal event
   "merged into Tn"; the CMS forgets the younger and raises no separation cue for it).
4. **M3 re-offer before opening**, as the safety net, with the same-look rule that keeps real separations.

Measured effect of 1 + 2 (+ 3 and 4 idle in that run) on `TEST_MOON_KKV_ATTACK`: one track per object, no number jump, no Ku miss.
Cost: nil against the budget (no new update, a few gate multiplications, a prefiltered pair test per second).

**Then:**

- **TM-2, ownship compensation (M5)**: lever arm and own acceleration from the navigation; check with a fast track
  (L9) through the ownship's burn and a 180 deg turn.
- **TM-3, separations (M6)**: parent / child, with a scenario where the KKV launch is detected (a plan or a volume
  that sees 0.1 m² at 1650 km, or a launch closer to the ship); measure that the 5 children are kept and not merged.
- **TM-4, IMM (M7)** only if TM-1 leaves measurable lag (position error through long burns, KKV terminal divert at
  75 g), and only with compiled filters (numba), given the x100 budget.
- **Later (SINC):** a_g per CMS class (option b of M1) once the library's a_max are bounds rather than means; CSO
  handling (JPDA / MHT) if TM-3 shows mis-associations inside KKV groups.

---

## 7. Test plan

Fast tier, named tests (to add to `tests/test_track.py`; run only with the user's OK, `ask-before-tests`):

| Test | Checks |
|---|---|
| T1 `test_track_held_through_8g_burn` | synthetic target 80 m/s² for 10 s, track at L2 (8.8 s period): one track, no loss, no opening, number kept |
| T2 `test_manoeuvre_gate_bounded` | M1 gate values at dt = 0.1, 1, 8.8, 20 s; capped at `track_gate_dt_max_s` |
| T3 `test_nis_detects_burn` | detection within one update of the burn start; < 1 % false detections on 120 s of constant velocity |
| T4 `test_duplicate_tracks_merge_keep_older` | two tracks opened on one target: one left after 3 CMS cycles, the older number, its identity and classes, journal event |
| T5 `test_parallel_objects_not_merged` | two targets 400 m apart, same velocity, resolved: two tracks for 120 s |
| T6 `test_confirmed_plot_near_track_updates_it` | a confirmed plot inside a track's gate opens nothing |
| T7 `test_own_burn_keeps_fast_track` (TM-2) | an L9 track through a 65 m/s² own burn of 6 s: no loss |
| T8 `test_launch_opens_children_not_duplicates` (TM-3) | one parent, 5 children resolved: 6 tracks, parent number kept |
| existing | `test_track.py`: target held 120 s within 3 sigma, hand-over, loss of a vanishing target, no re-confirmation, both engines equal, TWS / Ku switching: must still pass (M1 widens gates: the "loss of a vanishing target" test may take longer to declare the loss: check its time bound) |

Scenario checks (headless, one at a time, the scratch scoring of section 3.1 kept as a tool if the user wants it):
`TEST_MOON_KKV_ATTACK` 150-200 s (one track on OBJ-1, T0 kept), `TEST_MOON_KKV_MANOEUVRE` whole run (no duplicate held, no loss at the
burn), a KKV launch scenario seen by the radar (TM-3). Every check compares counts (openings, losses, duplicates,
number changes per true object); the frozen snapshots are not concerned (the tracker is not in them).

---

## 8. Decisions for the user [D]

| # | Decision | Proposed |
|---|---|---|
| D1 | MVP content | M1 + M2 + M4 + M3 (TM-1); M5 next (TM-2), M6 with a detected launch (TM-3), M7 only if measured lag |
| D2 | a_g of the manoeuvre gate | constant, the radar's KKV class 98.07 m/s² (10 g) (`track_gate_accel_mps2`); per CMS class later |
| D3 | gate growth cap | `track_gate_dt_max_s` = 10 s |
| D4 | cluster on a large envelope | `track_cluster_env_hpbw` = 0.25 Ku beamwidth |
| D5 | manoeuvre test | per update, chi-square 99 % (`track_manoeuvre_p` = 0.99); raised noise held `track_manoeuvre_hold_s` = 5 s |
| D6 | merge test | chi-square 6 dof at 99.9 % for 3 consecutive CMS cycles (`track_merge_p`, `track_merge_cycles`) |
| D7 | merge keeps | the older number, its level, identity, classes and operator work; the younger's identity only if the older's is pending |
| D8 | never merge | two tracks updated by two plots of one look; a parent and its child within 20 x `track_split_window_s` |
| D9 | re-offer before opening | yes, nearest track whose M1 gate holds the confirmed plot, except the same-look rule (`track_split_window_s` = 0.5 s) |
| D10 | lost-track coasting for re-acquisition | keep a lost track's prediction (not drawn, no Ku time) for `track_gate_dt_max_s`, a new plot in its gate takes its number back |
| D11 | child numbering | new numbers with a parent link shown in the data block (`T7 <- T0`), [D] against `T0.1` |
| D12 | ownship compensation | lever arm and own acceleration from the navigation, `track_own_motion` = true (TM-2) |
| D13 | Player | show "merged into Tn" and "manoeuvre" in the track's data block and the events |

---

## 9. TM-1 results (coded, 13 December 2026)

The user accepted D1-D13 with the proposed values on 13 December 2026. TM-1 is coded in `radar/loop/track.py` (with
`cms/cms.py` for the CMS memory, `radar/loop/confirm.py` for the observability of the Ku confirmations and the S plots,
`ui/common/sim_view.py` for D13). Radar data only: the gates, the tests, the merge and the observability use the
tracks' own measures and filters, the radar's navigation and the planner's own face rule; Truth only in the scratch
scoring.

### 9.1 What is coded

| Measure | Code | Values (`[tool.loop]`, status D, source this study) |
|---|---|---|
| M1 manoeuvre gate | `TrackManager.env_km` (0.5 a_g dt^2, dt since the last update, capped), added to the S association gate (range and angle), to the Ku update's range gate (`run_gate`, at the echo's instant) and to the re-offer / re-acquisition gate; the Ku update sent as the cluster when the envelope across passes a share of the Ku beam | `track_gate_accel_mps2` = 98.0665 (D2), `track_gate_dt_max_s` = 10 (D3), `track_cluster_env_hpbw` = 0.25 (D4) |
| M2 manoeuvre detection | `_update_pos`: one position update's NIS above the chi-square quantile (3 dof) inflates the covariance by the envelope before the update, raises the process noise to a_g / sqrt(3) for the hold time; event `manoeuvre`; the NIS kept for the CMS is the one before the inflation | `track_manoeuvre_p` = 0.99, `track_manoeuvre_hold_s` = 5 (D5) |
| M4 duplicate merge | `_merge_duplicates` each CMS cycle: exact prefilter (\|dx\| > K (s_a + s_b), s = sqrt(trace P_pos), range-sorted sweep), then the 6-dof chi-square on the predicted states; `_merge`: older kept (number, level, identity unless pending, classes, its merges list), the younger's position as one measure if more recent, the younger `dropped` "merged into Tn", the older's `merged` event; the CMS forgets the younger and withdraws the pair's separation cue (`ProvisionalCMS.merged`) | `track_merge_p` = 0.999, `track_merge_cycles` = 3 (D6, D7) |
| D8 | two tracks updated by two plots of one look (`_by_look`) are not merged while that look is within the last `track_merge_cycles` CMS periods; parent / child hook `Track.parent` (TM-3) | (none new) |
| M3 re-offer | `open`: a confirmed plot first offered to the live tracks (nearest whose M1 gate holds it), not to one updated by another plot within the split window or by a plot of its own look; event `plot re-offered` | `track_split_window_s` = 0.5 (D9) |
| D10 re-acquisition | a lost track kept in `coast` (not drawn, no Ku time, the CMS keeps its memory: `ProvisionalCMS.held`) for `track_gate_dt_max_s`; a confirmed plot in its gate takes its number back (event `re-acquired`) | (D3's value) |
| D13 display | data block `MAN` while manoeuvring, `NOT OBS` when not observable; Info: "manoeuvre detected", "merged NExxxx at t", "observable: no"; a merged track's Info "merged into NExxxx"; journal track events `manoeuvre`, `merged`, `dropped` (why "merged into Tn"), `plot re-offered`, `re-acquired`, `not observable`, `observable` | |
| Observability (user, 13 December 2026) | `observable_face`: the planner's rule (`optimizer.face_of` zone and scan cone, the band's scan limit at its frequency, the mission's eps window, the structure mask above `ship.block_mask_db`); every Ku look (track update at scheduling and at execution, Ku confirmation) takes its face from it; no face: no look, no miss (option A), the track coasts "not observable" and resumes with its number; S plots from a direction no face covers are dropped before the tracker | (none new) |

Values stamp: `de6aaccce073835d` -> `eebd279c58d985ae` (8 new `tool.loop` entries).

### 9.2 Scenario checks (scratch, same seed and plan as section 3: RULES LIGHT of t = 0, no re-planning)

Scripts: `C:/Users/MAIN_PC/AppData/Local/Temp/claude/s/668164462454/scratchpad/tm1/` (`run_trk2.py` instrumented run,
`summary.py` table, `analyse.py` detail). "Lost mid-run" excludes the end of the run; the KKVs reach the ship at
about 547 s, their tracks end between 532 and 547 s (not observable as they pass under the ship, then no S detection).

| Run | Openings | Lost before the KKVs' arrival | OBJ-1 number | Ku misses | Duplicate time | Merges (two objects merged) |
|---|---|---|---|---|---|---|
| TEST_MOON_KKV_ATTACK, as coded (section 5) | 10 | 4 | jumps T0 -> T3 | 13 | 21 s | - |
| TEST_MOON_KKV_ATTACK, prototype ABCDE | 6 | 0 | T0 kept | 0 | 6.5 s | 0 |
| **TEST_MOON_KKV_ATTACK, TM-1** | 7 (1 OBJ-1 + 6 for 5 KKVs) | **0** | **T0 kept** | **0** | 11.5 s (KKV group) | 1 (0) |
| TEST_MOON_KKV_ATTACK, TM-1 with the permanent D8 block (first version) | 7 | 0 | T0 kept | 0 | 118 s (two tracks converged onto one KKV, held 60 s) | 0 |
| TEST_MOON_KKV_MANOEUVRE, as coded | 10 | 3 | T0 lost, T1 + T2 held 231 s | 10 | 247 s | - |
| TEST_MOON_KKV_MANOEUVRE, prototype ABCDE | 6 | 0 | T0 kept | 3 | 14 s | 0 |
| **TEST_MOON_KKV_MANOEUVRE, TM-1** | 7 (1 OBJ-1 + 6 for 5 KKVs, one merged at 439 s) | **0** | **T0 kept** (burn, 4 turns, own burn) | **0** | 7.5 s (KKV group) | 1 (0) |
| TEST_MOON_MASS_RAID, TM-1, 0-390 s only (wall limit) | 8 (4 ships + 1 duplicate merged at 11 s, 3 KKVs from 374 s) | 0 | - | 4 | 3.5 s | 1 (0) |

- The manoeuvre itself (OBJ-1's 8.4 g burn) no longer costs anything: one track, number and classes kept, no Ku miss.
- What remains is the KKV group (closely spaced objects, 0.4 to 3 km): an extra opening when a plot of a KKV falls
  within 0.5 s of a neighbour's update (the same-look rule opens rather than absorbs), and nearest-object swaps
  inside the group. TM-3 (separations) and a CSO method are the next levers; no pair of objects was merged.
- The raid could only be played to 390 s in the 600 s window (the arrivals are at 554-649 s): the 150-KKV phase
  is not measured. HOST-1 was never tracked: it sits at el -63 deg, 88.5 deg off F0, a direction no face covers (the
  Player's NE0005 case); its S plots are now dropped (7 in the run) instead of opening a track updated in Ku with a
  widened beam.
- Manoeuvre detections: 20 to 24 per run (OBJ-1's burn, the ownship's burn and turns, KKV track starts); re-offers
  (M3): 0 (M1 associates those plots at detection time, as in the prototype); re-acquisitions (D10): 1 in the TM-1
  run before observability (a KKV track at its arrival, 532 -> 534 s, its number kept).

### 9.3 Observability and range (asked by the user, 13 December 2026)

| Run | Tracks entering "not observable" | Ku looks not sent | S plots from no face (dropped) | Ku confirmations without a face | Tracks opened beyond their volume's range_km |
|---|---|---|---|---|---|
| TEST_MOON_KKV_ATTACK | 3 (532-534 s, KKVs passing under the ship) | 3 | 49 (6 between 171 and 410 s, 43 after 500 s; el -38 to -63 deg, 75 to 92 deg off the look's face) | 0 | 7 of 7 |
| TEST_MOON_KKV_MANOEUVRE | 3 (532-533 s, KKVs passing under the ship) | 6 | 54 (from 18 s on, el -38 to -52 deg, 75 to 77 deg off the look's face: just past the S scan limit) | 0 | 7 of 7 |
| Mass raid (0-390 s) | 0 | 0 | 7 (HOST-1 at 3-12 s, 88.5 deg off F0; 4 at 75 deg) | 0 | 8 of 8 |

- S plots from a direction no face covers did reach the tracker before this change (they are the measured
  directions of detections whose look was at the edge of its face: the target's offset plus the angle noise).
- Every track of these runs is opened beyond its volume's `range_km` (S01: 500 km; OBJ-1 opened at 2260 km, the
  KKVs at 500-580 km, the raid's ships at 1600-2600 km): the S search detects past the range the volume was sized
  for, and nothing stops a confirmed plot there from opening a track. Unchanged, as asked.

### 9.4 Ownship (D12): the attitude part

Checked (user's report of 13 December 2026: one change of the ownship's attitude doubles every track in the Player):
the tracker already holds its states in inertial axes centred on the ship. Every measure is turned to those axes
with the radar's navigation at its instant (`ConfirmManager.rot(t)`: `RadarInputs.nav_many` or the navigation
message's `q_ship_to_icrf`, the ship's own data): the S plots in `confirm.detect` (`d_in = rot(t_look) @ d_meas`),
the Ku measures in `track.judge` (`rot(t_b) @ ...`); every prediction is turned back to the ship's axes at the
look's instant (`_task`, `judge`, `_in_volume`, `snapshot`). TEST_MOON_KKV_MANOEUVRE (ownship turns at 60, 150, 225 and
300 s at 10 deg/s, own burn at 250 s): no opening within 40 s of any turn or of the burn, T0 kept the whole run, no Ku miss; one manoeuvre detection at each (the NIS rise of section 3.5, absorbed by M2). So the duplicates the user saw in the Player do not come from
the filter's frame; open point: reproduce them in the Player (the background re-planning swaps the engine at each
attitude step: `replan.swap_engine` + `TrackManager.adopt`; the display carries each track from its ship axes at
t_s to the shown instant with Truth's attitude, `sim_view._draw_tracks`). Test added: `test_ship_turn_keeps_track_and_velocity`.

The translation part (lever arm, own acceleration) is not coded: subtracting the navigation's total acceleration
would remove the ship's gravity but not the target's (the CV model has none), an error of the central body's gravity
(1.6 m/s2 at the Moon) on every track; the thrust-only acceleration needs the central body's gravity at the ship
(GM and the navigation's position) or the propulsion's commanded thrust: decision for TM-2.

### 9.5 Cost

- One predict + position update: 54 microseconds, as before (53): the M2 test reuses the update's own inverse.
- M4 per CMS cycle (1 s): 0.15 ms for 10 tracks, 0.28 ms for 100, 3.5 ms for 1000 spread tracks (the exact
  prefilter leaves few pairs; a dense raid leaves more): within the x100 budget up to a few hundred tracks, to watch
  beyond (numba if needed).
- Observability: 17 microseconds per Ku look and per S plot (the face rule in floats, one blockage look-up).
- Scenario runs: 214 to 294 s of wall time for 550 s of TEST_MOON_KKV_ATTACK / TEST_MOON_KKV_MANOEUVRE, the same as the coded tracker
  (230 to 313 s) and the prototype (183 to 316 s).

### 9.6 Tests added (fast tier, `tests/test_track.py`; run since in the fast battery of 13 December 2026 night, which passed but for `test_verdict_on_the_frozen_missions`)

T1 `test_track_held_through_8g_burn`, T2 `test_manoeuvre_gate_bounded`, T3 `test_nis_detects_burn`, T4
`test_duplicate_tracks_merge_keep_older`, T5 `test_parallel_objects_not_merged`, T6
`test_confirmed_plot_near_track_updates_it`, D10 `test_lost_track_reacquired_keeps_number`, observability
`test_no_face_direction_not_updated_no_miss`, D12 attitude `test_ship_turn_keeps_track_and_velocity`; T7
`test_own_burn_keeps_fast_track` and T8 `test_launch_opens_children_not_duplicates` skipped (TM-2, TM-3). The
existing `test_vanishing_target_lost` still expects a loss: M1 widens the Ku gate, the loss still comes from the
misses (3) or the uncertainty; its time bound is "after 30 s".

### 9.7 Open points

- KKV groups (CSO): an extra opening and nearest-object swaps remain (TM-3, then JPDA / MHT if needed).
- The Ku confirmation of a direction no face can point at in Ku keeps its task on the S look's face timeline (no
  look sent, its duration still reserved): never happened in these runs.
- The raid's 150-KKV phase needs a run longer than 600 s of wall time (one scenario second costs about 1.4 s of wall
  time in this scratch run, Truth scoring included).
- The Player's duplicates on an attitude change (section 9.4): to reproduce in the Player.
- TM-2 translation: gravity model decision (section 9.4).

### 9.8 User decisions after TM-1 (13 December 2026)

- D8 as adjusted after measuring (the block on merging two tracks updated by two plots of one look lapses after 3 CMS
  periods with no new shared look): validated.
- TM-2, the translation part of D12: option (a), compensate the ship's thrust only, with the central body's gravity at
  the ship computed from GM and the navigation position (removing the navigation's total acceleration would also
  remove the ship's gravity but not the target's: a 1.6 m/s2 error on every track near the Moon). To code in TM-2.
