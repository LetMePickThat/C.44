# Flight of the launched RVs: specification for the implementer

State on 6 December 2026. This note gathers every variable of the flight of the RVs launched by the ships of a
scenario, the decisions taken so far and the reasoning behind them, and where the work plugs into the code. Its
source is the entry "Phase 6: RCS of the calculator in Truth, full attitude and launch of the RVs (6 December
2026)" of `Decision_journal.md` and the user's answers of the same day.

## 1. Context and scope

- The project serves a **video game set in 2050**. The ships (NISO, the ownship) and the RVs are fictional;
  deviations from real life are acceptable when they simplify (user).
- The work concerns **Truth only**: the global scenario simulator `app/truth/` (with `app/sim/` for the runs and the
  live editing; propagation `truth/propagate.py`, attitudes `truth/attitude.py`, scenario format `truth/scenario.py`,
  editor `ui/gui/scenario_window.py` and `ui/common/`). The radar model (`radar/`) and its target classes
  `[targets.*]` of `radar_system.toml` **are not changed**: the RV class keeps `accel_max_mps2 = 98.0665` for the
  radar; the propulsion values below go to **new keys used by Truth only**.
- Game value (user, 6 December 2026, for information): the largest acceleration of a NISO-type ship is about
  **1.3 g**. The C4 test's target accelerating 2 g throughout is therefore beyond a ship (it stands for a stressing
  case of the DACS budget); a 1.3 g ship manoeuvring during the whole approach is the realistic case to look at. The
  values in place are not changed (the radar class SHIP: `accel_max_mps2` 1 g; `sim.ship_manoeuvre_class`).
- Truth simulates the RVs of every side, our own interceptors included. Every fired RV, friend or foe, is launched
  by a ship and leaves it. **Standalone RVs** (appearing in flight, as today: an object of class RV with a relative
  state and a `pn` manoeuvre) **stay possible**.
- Order of work validated by the user: **A** parameters, **B** scenario format, **C** flight (propagation and its
  compiled path), **D** attitude type `thrust`, **E** editor, **F** RCS truth tables (separate, not part of this
  note). A full test battery (N3) and a commit after C-D and after F, each only with the user's OK.

## 2. Variables

Proposed key names; section `[sim.rv_launch]` of `app/radar_system.toml` unless said otherwise. Every key follows
the file's format `{ value, unit, status, source, date }` (status V = validated by the user) and is read with
`P.get("sim.rv_launch.<key>")` (`infra/params.py`). All values are editable and "to test in a scenario" (user).

### 2.1 Propulsion and agility of an RV

| Proposed key | Value | Unit | Meaning / source |
|---|---|---|---|
| `eject_speed_mps` | 75 | m/s | ejection speed out of the cell, normal to the deck, relative to the ship |
| `ignition_dist_m` | 10 | m | main motor ignition at this distance from the ship |
| `motor_accel_mps2` | 245.17 (25 g) | m/s2 | solid main motor, single burn, axial thrust along the nose (+Z body), constant acceleration |
| `motor_dv_mps` | 3000 | m/s | delta-v of the main motor (burn time = 3000 / 245.17 = 12.2 s) |
| `dacs_accel_mps2` | 735.5 (75 g) | m/s2 | divert and attitude control system (DACS; on the FR model, 16 lateral carbon nozzles in 8 pairs), lateral acceleration, normal to the body axis |
| `dacs_dv_mps` | 1000 | m/s | separate delta-v budget of the DACS; empty budget: no more divert |
| `dacs_reserve_mps` | 700 | m/s | part of the DACS budget kept for after the main motor's burn-out: during the burn the DACS may spend at most `dacs_dv_mps - dacs_reserve_mps` = 300 m/s (C6, user 6 December 2026) |
| `slew_rate_dps` | 360 | deg/s | RV agility, every axis |
| `slew_accel_dps2` | 360 | deg/s2 | RV angular acceleration, every axis |
| (existing) `sim.pn_n` | 4 | - | navigation constant of the proportional navigation, already in `[sim]` |

Notes:
- the masses are not modelled: the accelerations are constant (user's values in g, g = 9.80665 m/s2);
- the old radar value "10 g divert" (98 m/s2) was judged too low for Truth by the user; it stays for the radar class.

### 2.2 Launch cells of NISO (ownship)

Measured by the user on `app/assets/models/LP_NISO.obj` (ship frame: Z = nose / roll axis, the four radar faces
around it; the radiators lie in the "wings" plane, ship +-X) and rounded to multiples of 5 cm.

| Proposed key | Value | Unit | Meaning |
|---|---|---|---|
| `niso_blocks` | 2: `+Y` (back) and `-Y` (belly) | - | two blocks 180 deg apart, on the two quadrants without radiators |
| `niso_deck_y_m` | +-7.10 | m | flat deck of each block, ship frame |
| `niso_deck_x_m` | -4.00 .. +4.00 | m | width of the deck: two sets across, 0.80 m gap between them |
| `niso_deck_z_m` | -106.70 .. -89.30 | m | length of the deck: 8 sets along |
| `niso_set_pitch_m` | 2.20 | m | pitch of the sets along z |
| `niso_cell_pitch_m` | 0.90 | m | pitch of the cells |
| `niso_sets_per_block` | 16 (2 across x 8 along) | - | 128 cells per block, 256 on the ship |
| `niso_cells_per_set` | 8 (2 x 4) | - | |
| `set_interval_s` | 0.5 | s | within one set, one shot every 0.5 s |

Keys as coded (step A1): `niso_deck_y_m`, `niso_deck_x_min_m` / `niso_deck_x_max_m`, `niso_deck_z_min_m` /
`niso_deck_z_max_m`, `niso_set_pitch_m`, `niso_cell_pitch_m`, `niso_sets_across` / `niso_sets_along`,
`niso_cells_across` / `niso_cells_along`, `set_interval_s`; the two blocks +Y / -Y have no key.

Layout derived from these values (confirmed by the user): 4 cells across x per set (4 x 0.90 = 3.60 m; 2 sets +
0.80 m gap = 8.00 m, the deck width) and 2 cells along z (1.80 m inside the 2.20 m set pitch; 8 sets:
7 x 2.20 + 1.80 = 17.20 m against a deck of 17.40 m).

Ship frame vs the OBJ file (`[ship]` of `radar_system.toml`, `radar/rf/environment.py`): the ship frame is the model
turned 180 deg about X (`model_nose_axis = "-Z"`) with z = 0 at the radar apertures' station
(`model_array_station_z_m = -59.298`), so x_ship = x_model, y_ship = -y_model, z_ship = -z_model - 59.298. The deck
values above are in the **ship frame** (aft part of the hull, near the radiator wings at ship z -116.5 .. -66.0 m).

Rules:
- the cells are **normal to the deck**: an RV of the +Y block leaves along ship +Y, one of the -Y block along -Y;
- the **16 sets of a block fire in parallel**: up to 16 RVs every 0.5 s per block;
- **default block: the one on the target's side** (sign of the target direction's Y component in the ship frame);
  the scenario may force one;
- **salvo order: the sets are filled from fore to aft** (confirmed): fore = toward the nose (+Z), the set nearest
  z = -89.30 m first; beyond 16 RVs, the next shot of each set leaves 0.5 s later;
- **a block's 128 cells all used: the next RVs take the other block** (user, 6 December 2026: "a game detail");
  both blocks used (256): the cells are used again in the same order (no limit, gameplay; implementer's choice,
  to be changed on request);
- the propagated ship state is its **centre of gravity, at the centre of the model for now** (user, 6 December 2026;
  the existing key `ship.model_cg_z_m = 0.0`, model z, on the axis: ship z = -59.298 m). A cell's position relative
  to the CG is therefore (x, y, z_ship + 59.298) m in the ship frame; `radar/rf/environment.ARRAY_FROM_CG_M` already gives
  the CG -> apertures offset the same way.

### 2.3 Launch from an enemy ship (simple rule)

| Proposed key | Value | Unit | Meaning |
|---|---|---|---|
| `enemy_launch_radius_m` | 10 | m | the single launch point lies this far from the hull axis (game value, user: "it does not matter for the game") |
| (same) `set_interval_s`, 16 in parallel | 0.5 | s | the same intervals as NISO |

- the cells are normal to the hull, in one plane at **mid-length**, on the side facing the target; **every RV of the
  ship leaves from the same point**;
- ejection normal to the ship's axis, toward the target's side, at `eject_speed_mps`;
- **no cell limit** for an enemy ship (user, 6 December 2026: a gameplay mechanic, the player decides).

### 2.4 Existing simulator values that apply

| Key | Value | Meaning |
|---|---|---|
| `sim.step_s` | 0.1 s | fixed RK4 step of the truth (split at events) |
| `sim.log_step_s` | 1 s | recording interval of the truth |
| `sim.checkpoint_s` | 10 s | full state kept for the live editing (`LiveSim.checkpoint`) |
| `sim.pn_n` | 4 | navigation constant |
| `sim.use_numba` | true | compiled kernels (`truth/fast.py`); the numpy path must give the same results |

## 3. Flight of a launched RV: decisions and reasoning

Phases, in order:

1. **Ejection**: the RV appears in its cell at the launch time, with the ship's velocity plus the rotation term
   w x r plus `eject_speed_mps` along the cell axis (normal to the deck for NISO, toward the target's side for an
   enemy; section 4, C4-C5). Its body attitude at launch: nose along the cell normal (C4).
2. **Coast to ignition**: no thrust until the RV is `ignition_dist_m` (10 m) from the ship.
3. **Pitch-over**: the body turns toward the wanted thrust direction (toward the predicted intercept point),
   **limited by the RV agility** (360 deg/s, 360 deg/s2; user's answer 3: "limited"). Reason: the main engine is
   fixed along the nose; the DACS orients the body, hence the thrust. **The limited pitch-over drives the thrust
   direction** (user, 6 December 2026): the main motor thrusts along the real nose given by the attitude, not along
   the wanted direction.
4. **Main burn**: 25 g axial along the nose until `motor_dv_mps` (3 km/s) is spent (~12.2 s). Before the end of the
   pitch-over the thrust is pointed **toward the predicted intercept point (PIP)**.
   - **PIP**: computed with the target at **constant velocity**, **recomputed at every step** (user's answer 2).
5. **Guidance**: **proportional navigation takes over during the main burn, as soon as the pitch-over ends**
   (user's answer 1b; end of the pitch-over at 0.01 deg, C2): **the main motor and the DACS together realise the PN
   command** (user, 6 December 2026): the motor's axial thrust along the real nose plus the DACS lateral acceleration
   (normal to the nose, up to 75 g, within its 1000 m/s budget) combine to give the commanded acceleration, with the
   saturation rules of C1 (below 25 g the motor surplus goes along the line of sight, rule 1(a)) and the DACS
   reserve of C6 (300 m/s at most during the burn, 700 m/s kept for after burn-out) (section 4). The existing PN law of the simulator applies
   (`truth/propagate.py`, `LiveSim._accel`, and `truth/fast.pn_command`: navigation constant `sim.pn_n`, command normal to
   the line of sight); the acceleration bound of a launched RV is the new DACS / motor values, not the radar class's
   `accel_max_mps2`.
6. **After the burn**: DACS only (lateral, budget permitting, the reserve kept by C6); empty budget: ballistic.
7. **End**: as today, the guidance ends when the range opens again; the miss distance is the closest approach over
   the step (`_pn_update`). What Truth records per launched RV: C7.

Throughout: **gravity applies** (central body, J2, other bodies, as for every object; user's answer 6).

Attitude (step D):
- the RVs get a **full attitude** as the ships (needed to read an el / az RCS map in step F): an RV's velocity need
  not lie along its body axis;
- **V1, option B (decided)**: new attitude type `thrust`: the attitude follows the commanded thrust direction;
  off thrust, **the seeker (nose) is aligned on the target**; thrust axis = nose +Z. For the launched RVs the user
  settled on 6 December 2026 that the limited pitch-over drives the thrust direction (section 3, phase 3), so the
  main motor's thrust follows the real attitude during the flight of a launched RV;
- **D1 answers (user, 6 December 2026)**: Q1 the attitude of a launched RV is recorded in Truth and the geometry
  reads its nose (aspect, RCS) instead of the velocity relative to the ship; Q2 option (a): the type `thrust` is the
  **default** of every standalone RV without waypoints (nose along the commanded acceleration, PN or burn; off
  thrust the seeker on its target), the existing scenarios' RV aspects and references change; Q3 a standalone RV
  off thrust and without target **holds its attitude**; Q4 "off thrust" = commanded acceleration below
  **0.1 m/s2**; Q5 the RVs flying waypoints use the RV agility 360 deg/s, 360 deg/s2 (keys `slew_rate_dps`,
  `slew_accel_dps2`) instead of the ownship's `repointing.*`. Coded **question by question** (user), one commit each;
- **V7, option A (roadmap, open points)**: the attitude drives the thrust (only its component along the real body
  axis, or none until aligned), propagation and attitude coupled step by step.

## 4. Points settled

Settled by the user on 6 December 2026 (first list): the limited pitch-over drives the thrust direction; the motor
and the DACS together realise the PN command; the cell layout and the fore-to-aft order of section 2.2; the ship's
centre of gravity at the centre of the model for now.

Settled by the user on 6 December 2026 (step C, points C1-C7):

- **C1, split between motor and DACS**: the motor gives 25 g along the real nose, the DACS the lateral part (normal
  to the nose, up to 75 g); the largest resultant is sqrt(25^2 + 75^2) = 79.06 g.

  | PN command | Behaviour |
  |---|---|
  | PN command a_c (normal to the line of sight) | Behaviour |
  |---|---|
  | below 25 g | **rule 1(a)**: the lateral part stays a_c; the surplus of the unthrottled motor goes **along the line of sight, toward the target**: wanted resultant = a_c + sqrt(25^2 - \|a_c\|^2) g x u_los (norm 25 g); the nose aims this resultant; a_c = 0 gives a push straight at the target |
  | 25 to 79.06 g | command realised exactly by motor + DACS (no surplus along the line of sight) |
  | above 79.06 g | saturated at 79.06 g, in the direction of the PN command |

  Remark 1 of section 4 bis, settled by the user on 6 December 2026 (option a): the direction is always defined, no
  overcorrection, the closing speed rises. Consequence: below 25 g the command is realised by the pointed nose; the
  DACS serves during the burn only between 25 and 79.06 g and to make up the lag of the agility (lateral part of the
  wanted resultant normal to the real nose). When the DACS cannot deliver (in-burn allowance of C6 spent, or budget
  empty), the motor alone acts along the real nose and the nose keeps aiming at the resultant of rule 1(a) with the
  lateral part clipped to 25 g.

  The DACS budget is debited by the lateral acceleration actually delivered; once it is empty the RV keeps only its
  axial thrust until burn-out, then flies ballistic.
- **C2, end of the pitch-over**: angle between the nose and the wanted direction <= 0.01 deg, the existing
  `attitude.REACHED_TOL_DEG`; no new parameter.
- **C3, intercept point (PIP)**: `target = "ship"`: the ownship's centre of gravity; an object id: that object's
  position; `<group>#<k>`: that member's position; in every case predicted with the target at constant velocity,
  recomputed at every step.
- **C4, ejection**: initial velocity = ship velocity + w x r (rotation of the ship, r = launch point from the CG) +
  ejection velocity, for NISO and the enemy ships; initial attitude: nose along the cell normal (NISO: +Y or -Y
  according to the block; enemy: toward the target's side).
- **C5, enemy ships**: ejection at 75 m/s as NISO, single point 10 m from the hull axis, at mid-length, on the side
  facing the target, normal to the ship's axis, every RV from that point.
- **C6, DACS delta-v**: every lateral acceleration actually delivered spends the 1000 m/s budget, during the main burn
  too; gravity losses are not counted. The DACS is **intermittent**: it switches on when a lateral correction is
  needed, off when not, and on again later, so as to **keep divert in reserve for after the main motor's burn-out**.
  After burn-out it serves the PN while its budget lasts; once empty, ballistic.
  **Reserve rule (remark 2, option a, user 6 December 2026)**: `dacs_reserve_mps` = 700 m/s is kept for after
  burn-out; during the main burn the DACS spends at most 1000 - 700 = 300 m/s, then stays off until burn-out (the
  motor alone acts, C1). After burn-out the whole remainder (at least 700 m/s) serves the PN, lateral up to 75 g.
  "Intermittent" is the result of C1(a): the DACS is on only when the wanted lateral part normal to the real nose is
  not zero.
- **C7, record of Truth per launched RV** (for the views and the tests; saved and restored by `checkpoint` /
  `restore`): `launch_time_s`, `ignition_time_s`, `pitchover_end_time_s`, `motor_end_time_s`, `motor_dv_used_mps`,
  `dacs_dv_used_mps`, `dacs_budget_empty`, `miss_distance_m`. **`miss_distance_m` = the existing `miss_km` of the
  row (`_pn_update`) x 1000**, no second computation (remark 3, confirmed by the user on 6 December 2026).

## 4 bis. Remarks checked before coding (settled by the user on 6 December 2026)

1. **C1 below 25 g** -> option (a): lateral part = PN command, motor surplus along the line of sight toward the
   target, nose on the 25 g resultant (C1 above). Options rejected: surplus along the RV velocity (b), rule kept as
   written (c).
2. **C6, reserve of divert** -> option (a): reserve of 700 m/s for after burn-out, 300 m/s allowed during the burn
   (C6 above). Options rejected: dead band in g (b), no DACS during the burn (c).
3. **C7, miss distance** -> `miss_distance_m` = `miss_km` x 1000 (C7 above).

Implementation choices of step C1 (6 December 2026, game details, to change on request):
- the salvo delay is counted **per launch** (RV j of a launch at t_s + (j // 16) x 0.5 s): two launches of one ship
  closer than their salvos may use a set twice within 0.5 s;
- the block `auto` is chosen at the launch instant from the sign of the target's ship-frame y (+Y when the target
  does not exist then); the cells are counted from the RVs of the ship already launched;
- the ownship's RVs have the identity `friendly`, an enemy ship's RVs its identity;
- an enemy ship's hull axis (user, 6 December 2026): its +Z when it flies waypoints, else the default attitude of
  the class SHIP (nose on its inertial velocity, `geometry.NOSE_RULES`), turning at the rate of that velocity's
  direction under the central body's gravity (for w x r); launch point 10 m from the axis on the target's side
  (perpendicular part of the target direction; no target or a target on the axis: any normal to the hull);
- the ownship's rotation for w x r: the angular velocity of its flown attitude at the launch (user, 6 December 2026);
- an RV whose launcher no longer exists at its launch time (impact) never leaves.

Settled by the user for step C3 (6 December 2026, the recommended options):
- ignition `ignition_dist_m` from the **cell** (which moves with the ship), i.e. at launch + 10 / 75 = 0.133 s, an
  event of the truth steps; burn-out at ignition + 12.24 s, an event too;
- the pitch-over starts **at the ejection** (the RV already turns during the 0.133 s of coast);
- PIP: target at constant velocity, smallest tau > 0 of |dr + dv tau| = V tau with V the motor's delta-v left; no
  root: the target itself; the nose turns onto it by the shortest turn (no roll command);
- slew law: `truth/fast.slew` (the ships' bounded slew) with 360 deg/s and 360 deg/s2; initial rotation of the RV =
  the launcher's;
- `turn_step_s` = 0.01 s (new key): the truth sub-steps while an RV under thrust has not finished its pitch-over;
  the thrust of a sub-step is along the mean of the nose at its two ends;
- implementation: the launched RVs' attitudes are stepped in Python one by one and a step with a motor running goes
  the numpy way (`_rk4`); a compiled version is for later if the cost shows (measure on a large salvo).

## 5. Scenario format (step B; identifiers settled)

A new list `"launches"` under the ship and under an object of class SHIP:

```
"launches": [{"t_s": >= 0, "n": >= 1,
              "target": "ship" | an object id | "<group>#<k>" | a launched RV "<launcher>/RV#<k>" (required),
              "block": "auto" (default, the target's side) | "+Y" | "-Y"   (NISO only)}]
```

- **targets (user, 6 December 2026)**: no limit except firing at oneself or at one's own RVs: an enemy ship may fire
  at NISO's RVs, NISO at an enemy's RVs, any ship at any object or group member;
- numbering: k = 0, 1, ... over the launcher's launches in list order (`scenario.launched_rvs`), as the members of a
  group; the ids of the objects and groups may no longer contain "/" (reserved);
- an object id renamed in the editor: the launch targets follow, its RVs' ids included (`rename_refs`);
- **guidance and attitude toward a launched RV (user, 14 December 2026)**: a manual `pn` manoeuvre of the ship, an
  object or a group (`"target"`), and an attitude waypoint of type `"target"` (`"id"`), may also name a launched RV
  `<launcher>/RV#<k>`, with the same exclusions as a launch: never the row itself nor one of its own RVs (an RV of
  the same side is allowed). The guidance waits for the RV to exist (before its launch) and stops as for any target
  once it is gone; an attitude waypoint may not start before the RV's appearance (launch time plus salvo delay,
  `scenario.validate`), and an RV gone afterwards logs "target missing" as an absent object. The editor offers the
  launched RVs (shown names) in the pn target and attitude target choices (`ScenarioTab.pn_targets`, `_other_rvs`);
  the pn target is a choice since then, no longer a free text;

- each launched RV becomes a row of its own, class RV, identity inherited from the ship;
- **identifier (settled by the user, 6 December 2026)**: internal id built from the **stable id of the launching
  ship**, never from its display name: `ship/RV#<k>` for the ownship (the row id of the ship is `ship`,
  `propagate._ship_row`), `<object id>/RV#<k>` for an enemy ship (e.g. `SHIP_1/RV#3`); the views and the Elements
  tree show the launcher's display name (`OWNSHIP/RV#3`, `ship.name` being renamable). Reason: `row_seed` derives
  the draws from the row id, and `first_change`, `checkpoint` and `restore` match rows by id; a rename must change
  neither;
- the editor holds them **under their ship in the Elements tree** (step E);
- validation and normalisation in `truth/scenario.py` (`validate`, defaults filled, clear error messages; the
  module docstring describes the format and must be updated);
- live editing: `sim/live.first_change` must return the launch time of a launch added, removed or changed (a
  launch changes the paths).

## 6. Where it plugs into the code

`app/truth/propagate.py` (class `LiveSim`, one row per propagated body, states `x` (n, 6) in km and km/s, ICRF axes of
the central body):
- `LiveSim.row_specs`: add the rows of the launched RVs (after the objects and the groups, or after their ship; the
  order of rows fixes the results, keep it stable and document it);
- `_Row`: per-row settings (today: impulses, burns, PN, Singer, acceleration bound `a_max_kms2`);
- `_event_times`: the launch times (and ignition / end of burn if they are events) split the RK4 steps;
- `_spawn`: today places relative-state objects and group members at their appearance time; a launched RV is
  placed there from its ship's state and attitude (`self.flyers[0].m` maps the ship frame to the inertial axes:
  `los = m @ d` in `_spawn`);
- `_accel`: the forces of the active rows (gravity, burns, PN command); the thrust of the launched RVs goes here;
- `_burning` / `_rk4_compiled`: the compiled step (`fast.rk4_step`) handles gravity, Singer and PN only; while a
  burn runs the step takes the numpy path (`_rk4`). Launched RVs under thrust can take the same way first; a
  compiled version later must give the same bits (pattern: `tests/test_sim.py`, numpy vs numba equality tests);
- `_pn_update`: PN start / end and miss distance per guided row;
- `checkpoint` / `restore` (`_STATE`): every new per-row state (phase, dv used, ...) must be saved and restored, or
  the live editing restarts give different results;
- `Truth`: add the record of section 4, C7.

`app/truth/attitude.py`: the flown attitudes (`Flyer`, the compiled `Fleet` via `truth/fast.fleet_step_all`); a new type
`thrust` (step D) and per-class agility (today SHIP and RV use the ownship's `repointing.*` limits "until classes
give their own": the 360 deg/s and 360 deg/s2 are those values for the RVs).

`app/truth/geometry.py` (G5 / G6): the default attitude of an RV is its velocity relative to the ship; a launched RV
with a full attitude uses it instead (needed by step F).

`app/ui/common/` and `app/ui/gui/` (step E): `ui/common/scenario_tab.py`, `ui/common/selection.py`,
`ui/gui/scenario_window.py`, `ui/common/maneuver_node.py` (forms, Elements tree).

## 7. Conventions of the project

- Units inside the propagation: km, km/s, s; in the parameter file: SI with the unit field.
- Body axes: Z = nose (roll axis), X Z = "horizontal" plane; ship frame = the ownship's body frame.
- Random draws seeded by the row's name (`row_seed`), never by its rank.
- Every new variable goes to `radar_system.toml` with its source and date (one parameter file for fast edits);
  `Documentation/reference/Parameter_traceability.md` is regenerated by the full test battery.
- Each decision recorded in `Decision_journal.md`; the roadmap's status table updated after each step.
- Tests in `app/tests/test_sim.py` style (one docstring per test); proposed: the ejection direction and speed per
  block, the 10 m ignition, the burn time (12.2 s) and the 3 km/s spent, the DACS budget never exceeded, the salvo
  timing (16 per 0.5 s, fore to aft), an intercept of the ship and of an object, numpy = numba, checkpoint / restore
  giving the same results as one run.
- Repository rules: commits as `LMPT <72825026+LetMePickThat@users.noreply.github.com>`; no line in commits or files
  naming the tools used to write the code.

## 8. Coding plan in small steps (progress tracker)

Rule (user, 6 December 2026): the code is written in small steps; **each step ends with a commit and a push**
("save regularly"), so that the work can resume at the first unchecked step after an interruption. Each step starts
by restating its purpose / inputs / outputs and asking every value it needs (project method); the tests are run
only with the user's OK. Update the box here in the same commit as the step (the commit is found with `git log -- Documentation/truth/RV_flight_specification.md`).

| Step | Content | Files | State |
|---|---|---|---|
| A1 | section `[sim.rv_launch]`: every key of section 2 (values confirmed by the user on 6 December 2026), load-time checks (reserve <= budget, positive values, whole counts, deck bounds and layout) and derived values (burn time, DACS in burn, 79.06 g, deck gap) | `radar_system.toml`, `truth/rv_launch.py` (`RV`, `load`), test `test_rv_launch_parameters` | **done** 6 Dec 2026 (test passed) |
| B1 | `launches` list under the ship and the SHIP objects: validation, defaults, error messages, module docstring | `truth/scenario.py` (`launched_rvs`, `launcher_of`, `_check_launches`, `rename_refs`), test `test_rv_launches_format` | **done** 6 Dec 2026 (test passed) |
| B2 | live editing: `first_change` returns the time of a launch added, removed or changed | `sim/live.py` (`first_change` RV by RV, renumbering included; `affected_rows`: the launched RVs read their launcher's path and attitude and their target's path), test `test_rv_launches_live_changes` | **done** 6 Dec 2026 (test passed) |
| C1 | rows of the launched RVs: ids (`ship/RV#<k>`, `<id>/RV#<k>`), block choice, cell per RV (sets fore to aft, 16 in parallel, 0.5 s), launch times as events; RVs placed and flying ballistic only | `truth/propagate.py` (`_rv_row`, `_Row.late`, `_launch_place`, state `rv_block` / `rv_cell` saved by `checkpoint`), `truth/rv_launch.py` (`salvo_offset_s`, `pick_block`, `niso_cell`), `truth/geometry.py` (`_specs`), `scenario.identity_of`, test `test_rv_launch_rows_and_cells` | **done** 6 Dec 2026 (test passed) |
| C2 | ejection (C4 / C5): ship velocity + w x r + 75 m/s along the cell normal, enemy single point; initial nose along the cell normal | `truth/propagate.py` (`_launch_place`, `_hull`, state `rv_nose`), test `test_rv_launch_rows_and_cells` (launch instants) | **done** 6 Dec 2026 (test passed) |
| C3 | per-RV phase state: coast to 10 m, pitch-over limited by the agility toward the PIP (C3), main burn 25 g along the real nose until 3 km/s; numpy path | `truth/propagate.py` (`_rv_attitude`, `_rv_wanted`, `_rv_burning`, `_rv_turning`, events ignition / burn-out, state `rv_m` / `rv_w` / `rv_dir` / `rv_t_po`), key `turn_step_s`, test `test_rv_launch_pitchover_and_burn`; whole `test_sim.py` 77 passed | **done** 6 Dec 2026 (test passed) |
| C4 | guidance: PN from the end of the pitch-over (0.01 deg), rule C1(a), DACS lateral with the 300 / 700 m/s reserve, DACS only after burn-out, ballistic when empty | `truth/propagate.py` (`_rv_control`, `_rv_command`, the RVs in `pn_rows` with a zero bound, state `rv_acc` / `rv_on` / `rv_dacs`) | code written; first runs: non-manoeuvring target hit (miss < 1 cm, DACS 155 m/s), a target accelerating 2 g or 6 g throughout escapes once the 1000 m/s are spent; test `test_rv_launch_guidance_and_dacs` passed; the C3 test adapted (after burn-out the velocity changes by the DACS spent, no longer ballistic); whole `test_sim.py` 78 passed -> **done** 6 Dec 2026 |
| C5 | Truth record C7 (`miss_distance_m` = `miss_km` x 1000) and save / restore of every new state in `checkpoint` / `restore` | `truth/propagate.py` (`Truth.rv`, `LiveSim.rv_record`; record also gives launcher, target, block, cell, launched), `truth/engine.py` (journal list `rv`, older journals still load), test `test_rv_launch_truth_record`; whole `test_sim.py` 79 passed | **done** 6 Dec 2026 |
| C6 | tests of section 7 (ejection, ignition, 12.2 s burn, budgets and reserve, salvo timing, intercepts, numpy = numba, checkpoint = one run); run with the user's OK | `tests/test_sim.py`: `test_rv_launch_numpy_equals_numba` (records equal to the bit, miss to 1e-17 km), `test_rv_launch_enemy_intercepts_the_ship` (miss < 1 um), `test_rv_launch_live_edit_resumes_as_a_full_run`, helper `_rv_engagement`; cost measured: 1 RV 0.12 s, a 128-RV salvo 7.9 s for 90 s simulated (all hit), the per-RV Python control loop dominating -> compiling `_rv_control` is the remedy if salvos of this size must run live; whole `test_sim.py` 82 passed | **done** 6 Dec 2026 |
| D1-Q1 | launched RVs: attitude `rv_m` recorded in Truth (`att_cols` = waypoint flyers then launched RVs; `att_ids`, `att_q`), the geometry (G5 / G6) and the view read their nose; checkpoint / restore and live edit keep the columns | `truth/propagate.py` (`att_cols`, `_record`, `restore`, `truth`), `truth/geometry.py` (docstring), test `test_rv_launch_attitude_in_truth` (the shadowed first copy of `test_rv_launch_guidance_and_dacs` removed) | **done** 6 Dec 2026 (test passed) |
| D1-Q2/Q3/Q4 | standalone RVs without waypoints (group members included): attitude type `thrust` by default (nose on the commanded acceleration = burns + PN + Singer from 0.1 m/s2, else seeker on the target of its `pn`, else attitude held), agility 360 / 360; initial nose on the velocity relative to the ship; paths unchanged | `radar_system.toml` + `truth/rv_launch.py` (key `thrust_min_mps2`), `truth/propagate.py` (`thr_rows`, `_thrust_start`, `_thrust_burns`, `_thrust_attitude`, `_nose_goal`, record by `fast.quats_of`), `truth/fast.py` (`nose_goal`, `thrust_attitude_all` / `_par`, `quats_of`), `sim/preview.py`, `truth/geometry.py` (rule `rv`, `_recorded_noses` vectorised), test `test_standalone_rv_attitude_thrust`; whole `test_sim.py` 84 passed; cost measured (Decision_journal) | **done** 6 Dec 2026 |
| D1-Q5 | RVs flying waypoints: agility 360 deg/s, 360 deg/s2 (SHIP and the ownship keep `repointing.*`); `rate_dps` of an RV waypoint up to 360 | `truth/attitude.py` (`limits`, `Flyer` bounds per class, `Fleet.a_max` / `w_cap`, `validate(cls)`), `truth/fast.py` (`_fly` per-attitude bounds), `truth/propagate.py`, `truth/scenario.py`, `ui/common/scenario_tab.py` (waypoint form bound per class), test `test_rv_waypoints_use_the_rv_agility`; whole `test_sim.py` 85 passed | **done** 6 Dec 2026 |
| E1-1 (with E1-3, E1-4, E1-5) | editor (recommendations validated by the user, 6 December 2026): a launch = an action "Launch" in the launcher's action list ("+ launch" for the ownship and the SHIP objects; line `t | Launch | n x RV -> target, block`), its form (time, count, target, block for the ownship only); new launch: 1 RV at the playback time (not before an enemy appears), toward the first object (ownship) or the ownship (enemy), block auto; targets offered: every row the validation accepts but the launcher and its own RVs (ownship's RVs shown by the ship's name); a class changed away from SHIP keeps its launches shown, refused by the validation, removable | `ui/common/scenario_tab.py` (`ActionList` launches, `_launch_form`, `_add_launch`, `ScenarioTab.launch_targets`, `_names`), test `test_scenario_editor_launches` | **done** 6 Dec 2026 (test passed) |
| E1-2 | Elements tree: one child per launch under its ship (`Launch 5 s: 16 x RV -> K1`), kept in step with the edits without rebuilding the tree; a click shows the ship's form with the launch's line chosen; Delete on it removes the launch | `ui/common/scenario_tab.py` (`_sync_launch_items`, `_launch_label`, `_launch_item`, `_open_launch`, `delete`), test `test_scenario_editor_launches_in_the_tree` | **done** 6 Dec 2026 (test passed) |
| E1-6 | a launched RV clicked in the 3D view: its launch chosen in the tree (under its ship), its line opened in the ship's action list | `ui/common/scenario_tab.py` (`_pick_from_view`, `_launch_item_of`), test `test_scenario_editor_launches_in_the_tree` | **done** 6 Dec 2026 (test passed) |
| E1-P | the editor's preview flies the launched RVs (user, 6 December 2026, option a): fine steps (0.1 s, `turn_step_s` while turning under thrust) up to the burn-out, then as the guided rows; `_rv_control` at each of their steps (row mask), the thrust passed as an inertial burn; a 16-RV salvo previews in 0.2 s (8.75 s before, ballistic), hits as the real computation | `sim/preview.py` (`_needs`, `_rk4_rows`, `step`, `_fine`), `truth/propagate.py` (`_rv_control(only=)`), test `test_rv_launch_in_the_editor_preview`; whole `test_sim.py` 88 passed | **done** 6 Dec 2026 |
| -- | N3 and commit of phase C-D with the user's OK; journal and roadmap | N3 launched by the user | **done** 6 Dec 2026: N3 PASSED in 70.0 min, reference cases 0 value changed (10 cases), traceability +24 entries (`sim.rv_launch`), Reference_cases.md 343 tests |

**F decisions** (the user, 6 December 2026, recommendations F-1 to F-8 validated): F-1 truth grid 0.5 deg, each cell the mean power of the calculator's 0.25 deg points (weights 1/4, 1/2, 1/4 per axis) plus their standard deviation in dB (for the future fluctuation law); F-2 three powers per cell PV, PH and the cross term C, so that the dual-polarised receiver gets sigma(psi) = cos^2 psi PV + sin^2 psi PH + 2 sin psi cos psi C for any angle psi of the transmitted e_v from the target's V; F-3 the 4 calculator frequencies that bracket each radar band (S 2.455-3.000 GHz, Ku 13.364-15.000 GHz), linear in power between them; F-4 Truth reads at the band centres today, the reader takes any frequency (radar in the loop, 6.4); F-5 tables versioned in `app/assets/rcs/` (now `app/assets/truth/rcs/`); F-6 default file per class `[sim.rcs_files]` (RV = FR), `rcs_file` per object or group (`none`: the class model); F-7 a scenario `rcs_offset_db` is still added to a table, the drawn class offset is not; F-8 FR only, FR_B once recomputed.

| Step | Content | Files | State |
|---|---|---|---|
| F1 | export of the compact truth table of a model from its Bounces + edges results (`out/<model>/S3`), radar bands read from `radar_system.toml`, with its report | `SER_CALCULATOR/tools/export_truth.py`; `app/assets/rcs/FR_truth.npz` (now `app/assets/truth/rcs/`; 25 MB, 361 x 720 cells, exported in 6 s) and `FR_truth.md` | **done** 6 Dec 2026 |
| F2 | Truth reads the tables: `truth/rcs_truth.py` (`Table.sigma_m2`, bilinear el / az with az wrapping, frequency interpolation, `aspect`: el, az, psi from the body attitude, the direction of the apertures and the transmitted field); the geometry uses them for every object with a file (full attitude recorded or flown; a body without one: X normal to its nose and the ICRF Z; field: the owner face's e_v, the ship's Z with no face, made normal to the line of sight); `Geometry.rcs_file`; `rcs_file` validated; a free key for the live edit | `radar_system.toml` (`[sim.rcs_files]`), `truth/rcs_truth.py`, `truth/geometry.py` (`_table_rcs`, `_frame_of_nose`, `_recorded_quats`), `truth/scenario.py` (`_check_rcs_file`), `sim/live.py`, tests `test_rcs_truth_table`, `test_geometry_reads_the_rcs_files` (`test_aspect_rcs_direction_and_structure` keeps the class model with `rcs_file: none`) | **done** 6 Dec 2026 |
| F3 | editor: "RCS file" in the form of an object and of a group (class default shown with its model, the tables of `assets/truth/rcs`, class model); the 3D view's panel tells where the RCS comes from | `ui/common/scenario_tab.py`, `ui/common/sim_view.py`, `truth/geometry.py` (`lazy_geometry`), test `test_scenario_editor_rcs_file`; whole `test_sim.py` 91 passed | **done** 6 Dec 2026 |
| -- | N3 with the user's OK (expected: reference cases unchanged, as after the RV flight) | N3 launched by the user | **done** 6 Dec 2026: N3 PASSED in 81.5 min (the user using the app meanwhile), 10 reference cases unchanged (0 value differs), traceability +1 entry (`sim.rcs_files.RV`), Reference_cases.md 346 tests |

**Launch dispersion** (user, 6 December 2026): the RVs of one enemy salvo (one launch point, one instant) flew
exactly the same path. Option (a): a dispersion per launched RV (NISO's and the enemies'), drawn once from the
scenario seed and the RV's id (8 standard normals at once, stream `SEED_RV_DISPERSION`), switch
`[sim.rv_launch] dispersion` (false: the perfect flight); five steps, one parameter each, the user testing in the
app before the next. Steps D-1 to D-4 done; D-5 deferred to V7 (user, 6 December 2026).

| Step | Content | Files | State |
|---|---|---|---|
| D-1 | ejection speed: `eject_speed_mps` + `eject_speed_sigma_mps` (1 m/s) x z0 (3 sigma below the nominal speed); the ignition delay stays nominal (step D-3) | `radar_system.toml`, `truth/rv_launch.py` (`dispersion`, `eject_speed_sigma_mps`, `N_DRAWS`), `truth/propagate.py` (`_rv_draws`, `_launch_place`), test `test_rv_launch_dispersion_ejection_speed` (`test_rv_launch_rows_and_cells` without dispersion); demo scenario: SHIP_1's 4 RVs 0.2-1.1 m apart 1 s after launch, 1.5-11 m after 15 s, all 22 RVs hit | **done** 6 Dec 2026, to be tried in the app by the user |
| D-2 | ejection direction: tilted from the cell normal by `eject_dir_sigma_deg` (2 deg) x z1, z2 on two axes normal to it; the nose leaves along it (tip-off), the launch point unchanged | `radar_system.toml`, `truth/rv_launch.py`, `truth/propagate.py` (`_launch_place`), test `test_rv_launch_dispersion_ejection_direction`; demo scenario: SHIP_1's 4 RVs 1.6-7.5 m apart 1 s after launch, 20-128 m after 15 s, all 22 RVs hit | **done** 6 Dec 2026, to be tried in the app by the user |
| D-3 | ignition delay: `ignition_delay_s` (10 / 75 = 0.133 s) + `ignition_sigma_s` (0.05 s) x z3, at least 10 % of the nominal; the burn keeps its length; ignition and burn-out events per RV | `radar_system.toml`, `truth/rv_launch.py`, `truth/propagate.py` (`rv_draws`, `ignition_delay_s`, `_event_times`), test `test_rv_launch_dispersion_ignition_delay` (the C3, C5 and preview tests fly the nominal flight); demo scenario: SHIP_1's delays 0.103-0.153 s, its 4 RVs 2.4-7.8 m apart 1 s after launch, 30-125 m after 15 s, all 22 RVs hit | **done** 6 Dec 2026, to be tried in the app by the user |
| D-4 | main motor acceleration: `motor_accel_mps2` x (1 + `motor_accel_sigma_pct` (1 %) / 100 x z4), no clipping (load check: 3 sigma below 100 %); the delta-v `motor_dv_mps` stays fixed (solid motor: the charge is fixed, the burn rate varies), the burn time = dv / accel per RV; burn-out event, guidance (delta-v left, rule C1(a), 25 g clip, largest resultant) and Truth `motor_dv_used_mps` per RV; the DACS allowance in the burn unchanged (user, 6 Dec 2026) | `radar_system.toml`, `truth/rv_launch.py`, `truth/propagate.py`, test `test_rv_launch_dispersion_motor_accel` (the D-3 test: burn = dv / own accel); whole `test_sim.py` 96 passed | **done** 6 Dec 2026, to be tried in the app by the user |
| D-5 | thrust misalignment (0.2 deg, 1 sigma) | -- | **deferred to V7** (user, 6 Dec 2026: effect judged small; see the V7 table of `Roadmap.md`); the draws z5, z6 stay free for it |

## 9. Pointing jitter of the RVs (user, 6 December 2026)

**Why**: off thrust the seeker of an RV is held exactly on its target, so an RV aiming at OWNSHIP showed the radar
one frozen aspect, hence a constant RCS. A real RV oscillates about the perfect aim: its seeker (AD) has a tracking
error and measurement noise, and its attitude control (on-off DACS thrusters about a dead band) holds the body only
within a limit cycle.

**Decisions** (user, 6 December 2026):

| Point | Decision |
|---|---|
| phases | the whole flight (ejection, pitch-over, burn, guidance, off thrust) |
| sources | two independent sources, the seeker (AD) and the attitude control, 0.5 deg (1 sigma) each, on every axis (pitch, yaw, roll): 0.71 deg (1 sigma) per axis in all |
| law | pseudo-random: per source and per axis a sum of `n_sines` (3) sines of equal amplitude sigma x sqrt(2 / n), frequencies drawn uniform in 0.2-2 Hz (limit cycle of the dead band), phases uniform; drawn once per RV from the scenario seed and its id (stream `SEED_RV_POINTING`); a function of time, so the same at any instant whatever the record step, in the preview as in the full run |
| roll | oscillates too (it changes the azimuth and the polarisation angle psi) |
| objects | every RV (class RV): launched, standalone, flying waypoints |
| effect | the attitude of an RV as it is read (geometry: RCS, el / az; the 3D view's nose) = the flown attitude x the small rotation of the jitter (body frame); the trajectory, the guidance and the thrust are unchanged (V1 option B: the attitude follows the thrust, it does not drive it) |
| switch | `[sim.rv_pointing] jitter` (false: the perfect aim, tests) |

**Storage**: Truth keeps the drawn terms per attitude column (`att_jit`, (n_att, 3 axes, m terms, 3): amplitude rad,
angular frequency rad/s, phase rad; m = 2 x n_sines; zero amplitude for a body that is not an RV); a journal written
before has none (no jitter).

| Step | Content | Files | State |
|---|---|---|---|
| J1 | documentation and parameters `[sim.rv_pointing]` | this section, `radar_system.toml` | **done** 6 Dec 2026 |
| J2 | module `truth/rv_pointing.py`: load and checks, the terms of an RV, the jitter rotation (quaternions) at any instants, vectorised; test of its statistics | `truth/rv_pointing.py`, test `test_rv_pointing_jitter_law` | **done** 6 Dec 2026 (test passed) |
| J3 | Truth `att_jit` built by the propagation; `Truth.attitude` and the geometry (`_recorded_quats`) apply it; journal save / load (absent: none) | `truth/propagate.py` (`Truth.att_jit`, `_jit_terms`, `LiveSim._att_jit`), `truth/geometry.py` (`_recorded_quats`), `truth/engine.py` (`_TRUTH_ARRAYS`) | **done** 6 Dec 2026 (tests passed) |
| J4 | tests: an RV aiming at OWNSHIP sees its RCS vary, el / az within a few sigma of the perfect aim, the same at every run, preview = full geometry, jitter = false gives the perfect aim | `tests/test_sim.py` (`test_rv_pointing_jitter_in_geometry`; `test_geometry_reads_the_rcs_files` without jitter) | **done** 6 Dec 2026 (tests passed) |
| J5 | whole `test_sim.py` with the user's OK; the user tries it in the app | `tests/test_sim.py`: 4 tests assuming the perfect aim fly without jitter (`test_standalone_rv_attitude_thrust`, `test_rv_waypoints_use_the_rv_agility`, `test_object_flies_waypoints_toward_the_ship`, `test_aspect_rcs_direction_and_structure`) | **done** 6 Dec 2026: `test_sim.py` 99 passed (95 at the full pass, the 4 fixed then passed); behaviour checked in the app by the user (correct); N3 PASSED in 47.6 min, 10 reference cases unchanged (0 value differs), traceability +11 entries (`sim.rv_pointing`, `sim.rv_launch.motor_accel_sigma_pct`) |
