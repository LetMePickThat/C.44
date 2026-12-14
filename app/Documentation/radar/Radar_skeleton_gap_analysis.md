# What exists, what is missing: the radar skeleton of the final game

Written 10 December 2026 at the user's request ("I am not confident at all in the model: list precisely what exists
on the RF side and in the scheduling rules, and what is missing to reach a skeleton of the radar as it must be in the
final game, working on all its functions: search, tracking, calibration..."). Read from the code (`radar/`, `radar/loop/`,
`sim/`, now `truth/` for the Truth side) and the specifications, not from memory. Nothing here was decided when written: section 4 was
a proposal (its order accepted by the user the same day, A first: progress item SK-0). Section 2 is the state of 10 December 2026; the **Status** lines of section 3 record what was done since
(the progress page's phase SK follows them).

**Skeleton** (definition used here): every radar function present end to end in the play, at a simple but honest
level, in real time (x1 at least, x100 aimed), driven by the scenario's geometry as it evolves (attitude, bodies,
threats), with its resources accounted live. Fidelity is refined later, function by function.

## 1. Two worlds that do not do the same thing

| World | What it does | Where |
|---|---|---|
| **Plan** (mission preparation) | sizes, for ONE instant, the waveforms, pointings and loads of every function, and says whether the mission holds (verdict) | `radar/` (exact optimiser, rule-based planner, fast estimate) |
| **Play** (radar in the loop) | executes that plan look by look against the Truth of the scenario | `radar/loop/` (engine, scheduler, outcome), `truth/` (Truth, oracle), `sim/` (play runs) |

Most of the radar exists **in the plan as budgets** (averages per volume and face). In the play, **only the S-band
search is really executed**; everything else is a time reservation without action.

## 2. What exists, function by function

State: **E** = executed in the play; **B** = budget in the plan only (average load, no action in the play);
**T** = time reserved in the play, no action; **-** = absent.

### 2.1 RF and environment

| Function | Plan | Play | Notes |
|---|---|---|---|
| Look budget, Pd / Pfa, detector, fluctuation, straddles, scan loss, patterns (S and Ku) | complete | **E** via tables built from the plan per volume and scan bin (`radar/loop/tables.py`), Truth RCS fluctuation, detection draw | physics declared closed at V6.55.1 (V6.57.1 on 14 December 2026) |
| Sky noise (Sun, Earth, Moon, galaxy) | complete | **frozen**: the tables hold the plan instant's sky; the drift meter only SHOWS the gap (`truth/radar_drift.py`) | a body entering a beam after t_nav is not felt by the detection |
| Surface clutter of bodies | complete | **frozen** in the tables | same |
| Jamming (self-protection, stand-off, nulled faces) | complete (budgets, burn-through class) | **frozen** in the tables; burn-through **T** | no jammer appears or moves in the play |
| Eclipse (deaf while transmitting) | complete | **E** (common slots) | |
| False alarms | complete (relief included since V6.55.2) | **E** (drawn per look, out to the range listened to) | |
| Masking by the ship structure | complete | **frozen** (plan) | |
| Navigation pointing errors, lever arm (`radar/track/repoint.py`) | **B** (average losses in the budget) | - | |

### 2.2 Radar functions

| Function | Plan | Play |
|---|---|---|
| S search (waveforms per scan bin, lattice, scan order, revisits) | complete (exact; rules since 10 Dec) | **E** (the plan's pointings, dwell times and order) |
| Relief between volumes | complete | **E** (relief cells, their false alarms) |
| Ku confirmation of a detection | **B** (rate x cost per face, statistical) | **T** (no direction, no Ku look outcome: a detection is never confirmed or rejected) |
| Track initiation | **B** | **T** |
| Active tracking, updates, track physics (`radar/track/trackmodel.py`) | **B** (n tracks per volume and face, update rate) | **T** (no track exists in the play) |
| Domain of interest, threat score, track file, exact slice (6.4-DI) | coded **offline** (track file format, threat score, cost of a track: exact ~15 s, fast table) | - (the play has no tracks to feed them) |
| Radar characterisation (measurements only) | - | - |
| CMS interface (behaviour, identity outside the radar) | - | - |
| Calibration (S and Ku, per face) | **B** as a periodic time share (`cal_interval_s`, `cal_duration_s`) | **T** (time taken; no calibration state, no effect of a missed calibration) |
| Burn-through on a jammer | **B** | **T** |

### 2.3 Resources

| Resource | Plan | Play |
|---|---|---|
| S / Ku transmit time per face, priorities, deadlines, common slots, recharge pauses | complete (`radar/plan/scheduler.py`) | **E** (online scheduler, the same rule, compiled: `radar/loop/fastsched.py`) |
| Energy and power per face, ship power allocation over 4 faces (tiers, shedding P5 then P4, just need) | complete (`radar/plan/allocation.py`, `margin.py`) | **not accounted** (only the recharge pause rule; no live energy, no shedding) |
| Processing and memory per face (`radar/plan/compute.py`) | complete | not accounted |
| Heat (cooling) | inside the power budget | not accounted |
| Live display of resources | - | minimal: looks / detections / false alarms per second per face (M7, M17); the gauges are R5 |

### 2.4 Geometry: attitude, frames, faces

| Item | Plan | Play |
|---|---|---|
| Volume frames (ship, inertial, orbital, limb, body) | resolved **at the plan instant** (`radar/rf/frames.py`) | the pointings stay **fixed in the ship frame** of the plan instant (`p_dir_t`) |
| Re-pointing in flight (`radar/track/repoint.py`, design B3: each pointing turned into the face's (u, v) at its transmit instant, with the navigation) | designed; used for the average losses, the face-migration check and the compute cost | **not implemented**: a turning ship watches the wrong sky until the next plan |
| Face handover of a volume part crossing a face boundary | **B**: a check (load of the face left + load of the face entered <= 1, else alert) | - |
| Handover of a track between faces | - | - (no tracks) |
| Re-planning along the scenario | time profile (prep, minutes per instant); P6 (10 Dec): rule-based re-plan every `replan_period_s`, engine swapped | **E by steps**: measured on TEST_MOON_RV_ATTACK, 8 re-plans in 550 s of scenario, ~200 s of computing each (loaded machine): at x1 a plan comes out every ~3-4 min, not every 60 s |

### 2.5 Speed

| Item | Measured |
|---|---|
| Fast engine, S search only | x113 on TEST_MOON_RV_ATTACK (g-4, 9 Dec) |
| Exact plan of one instant (loaded machine, 10 Dec) | 109-577 s (mission_example to mission_frames) |
| Rule-based plan of one instant | 24-451 s; only 2-4 x faster than the exact (the exact was accelerated since the 8-52 min of the framing) |
| Fast estimate | milliseconds, but mimics the exact for the S time (calibration ratio) |
| Cost of one track (exact) | ~15 s; fast table 0.4-12 s first call then ms |

### 2.6 Truth side (the world)

Scenario format, orbital propagation, attitude by waypoints, RV flight and pointing jitter, RCS truth tables (FR
model by default), oracle answering each look with echoes (measurable quantities only), scoring file. Complete
enough for the skeleton; jammers and new bodies moving in the play depend on the radar side reading them live (2.1).

## 3. What is missing for the skeleton

Each gap: what, why it matters, size (S / M / L), dependency.

### A. Attitude and faces in the play (the grossest error today)
- **A1 Re-pointing at transmit time** (implement `repoint` B3 in the engine): the lattice of a volume kept in its own
  frame, each pointing turned into the ship frame with the navigation of the instant, the face that sees it chosen
  then. Without it every manoeuvre puts the search on the wrong sky. **M**. No dependency.
- **A2 Waveform by the actual scan angle**: the tables are already per scan bin: pick the bin of the actual (u, v),
  not the planned one. **S**, with A1.
- **A3 Face handover of the search**: positions crossing a boundary served by the neighbouring face, its load
  checked online (part of B). **M**, with A1 and B.
- **A4 Re-plan triggered by the attitude** (rotation since the last plan above a threshold), not only a period. **S**.
- **Status (10 December 2026): CODED** (4348020, radar/loop/pointing.py): A1 exact per look with the simulator's navigation
  of many instants (slices of tool.loop.repoint_step_s as fallback), A2 the planned waveform at the true scan angle
  (h(theta) in the outcome), looks turned beyond their face lost and counted (lost/s), A4 re-plan on
  replan_attitude_deg = 2 deg; A3 (handover to the neighbouring face) stays with B.
- **Status (13 December 2026): A3 handover per look CODED** with RT-5 (`Realtime_pointing_model.md` section 11.2 point
  8, value #40 `handover`): a look turned beyond its face's scan limit is served by the face that sees it; the
  receiving face's load is not checked (gap B).

### B. Online resource manager (R2)
- Live accounting per face of energy / power, S and Ku time, processing; the ship's power shared live.
- Online shedding (P5 then P4, never P1), just need, admission of new tracks (DI dynamic allocation).
- Re-plan triggers: attitude (A4), environment change (a body or jammer entering), overload, new threat.
- **L**. Needs A1 (loads move with the geometry) and, for the tracks, F.
- **Status (14 December 2026): PARTLY done, not closed.** Done: heat followed in time in the play with the search
  shed (P5 then P4) when the loop buffer is spent (TH-2, 12 December); the live allocator (RT-4: relief and face
  rebalancing live), the margin from the live loads (RT-5), re-plan triggers and rate cap in the play (RT-6, RT-6b;
  `Realtime_pointing_model.md` sections 10-13). Not yet: live energy / compute accounting per face, admission of new
  tracks, the receiving face's load at a handover.

### C. Planning fast enough
- Today 24-451 s per instant. Needed: seconds (re-plan at x1), sub-second for x100 or for the live preview.
- Ways: **incremental re-plan** (only the volumes whose geometry or environment changed beyond a threshold), **warm
  start** (previous frequency and spacing, one evaluation), one assembly pass, Ku budget reused when its inputs did
  not change; or plans prepared along the scenario before the play (R4, the preparation pack).
- **M-L**. A decision is needed: re-plan live, prepared plans, or both.
- **Status (14 December 2026): decided and built as the real-time model** (user, 13 December 2026: plans played
  without precomputation): RT-1 to RT-6b of `Realtime_pointing_model.md` (volume library prepared once, live waveform
  choice and geometry, live allocator, engine hot update, triggers, updates off the play's path); the live model is
  the Player's default. **CLOSED (user, 14 December 2026)** as a skeleton gap; what is left is followed under RT:
  RT-7 (the live model against exact slices, speed at x100) and RT-8 (background refiner, only if RT-7 shows misses).

### D. Live environment in the play
- Sky, body clutter, jamming per look from the geometry of the instant instead of the plan's frozen tables: the
  environment tables of rule-planner P1 become needed here (not for the planner's speed). **M**.
- **Status (14 December 2026): sky and surface clutter live** with RT-3 / RT-4 (`Realtime_pointing_model.md`
  sections 9-10: live sky per volume, surface clutter columns, background sky, coarse rise map), refreshed by the
  RT-6 triggers. **CLOSED (user, 14 December 2026)** for the sky and the surfaces; jammers appearing or moving in the
  play are followed under gap I.

### E. Ku confirmation in the play (R3, first part)
- A detection triggers a Ku look in its direction (the face that sees it), its outcome drawn (Ku tables), a false
  alarm rejected, a true target confirmed. **M**. Needs Ku tables per volume (the plan has the Ku budget).
- **Status (10 December 2026): CODED with a real queue** (user's choice: the queue in E, not in B; values E1-E17 [D],
  tool.loop.rm_cycle_s ... confirmed_memory_rr). radar/loop/confirm.py: every S detection (true or false alarm) is
  confirmed by the plan's mode (S2: pointed S touch, then per attempt a Ku look and the 7-beam cluster; KU1+7; KU7)
  with real looks answered by the oracle; each stage is a P2 task injected in the face's scheduler at the start of the
  manager cycle (10 ms) after its decision (end of the listening window), deadline = the volume's required latency;
  the plan's reserved confirmation load is no longer drawn (init / update / burn-through stay reserved until F).
  Measures: S angle error K x HPBW_S / sqrt(SNR) + the S/Ku bias; touch on the S tables + its margin; Ku from the
  plan's reference SNR x margin x (R_det / R)^4 x RCS ratio x beam gain at the real offset; range gate +/- 3 S cells,
  false alarms Pfa per cell over the gate; merge (E14) and no re-confirmation of a confirmed plot (E15) until F.
  The fast engine schedules 0.1 s ahead and goes back to the cycle when a task must enter (FastScheduler.snapshot /
  restore); the judging order is the decision instants, by cycles: played = headless, the Python engine the
  reference (one cycle at a time). Player: confirmed plots full, rejected gone, conf/s, rej/s, 95 % latency against
  the required one, the confirmation looks drawn; radar journal version 4. Tests tests/test_confirm.py (4, to run).
  Same day (user): the confirmation looks' echoes follow the search's eclipse rule (B3: lost in a common slot of
  their band, counted, cecl/s in the Player); E10 corrected: a Ku look takes its TIME ON AIR in the queue (pulses x
  pulse length x margin, the plan's Ku TX time; it was pulses x PRI by mistake). Not in E: the confirmations in
  progress at a plan swap (lost).
  (Still true of a swap of the whole engine, `radar/loop/replan.swap_engine`; since RT-5, 13 December 2026, a hot
  update of the plan by the real-time model keeps the confirmations, tracks and known plots in progress,
  `radar/loop/confirm.py`.)
- **Status (12 December 2026)**: tests/test_confirm.py run and passing after three defects fixed (progress item
  SK-E-fix).

### F. Tracking in the play (R3)
- Initiation, a simple filter (alpha-beta or Kalman; `trackmodel` gives the accuracy laws), update looks scheduled by
  priority / threat (DI), loss, association of several detections, tracks living in the domain of interest, cost
  cut-off.
- **Track handover between faces**: an update served by whichever face sees the track at that instant (natural once
  A1 exists).
- Speed: a track update must cost microseconds in the engine (not the exact's 15 s per track): the filter in the
  engine, the exact track cost kept for the slices.
- **L**. Needs E, A1, B (admission).
- **Status (12 December 2026): FRAMED and accepted** (`tracking/Tracking_domain_specification.md` section 6): threat levels
  given by the CMS (provisional CMS every 1 s, the radar only consumes them, new tracks at L4); TWS for L0-L3, Ku from
  L4; L10 for close hostile RVs (L9 at 0.1 s); F1-F12. **Coded and tested 13 December 2026** (`7e7f5c1`,
  `tracking/Tracking_domain_specification.md` section 6.5): opening from the Ku confirmation, first update 0.2 s, cluster update
  above 0.25 Ku beamwidth; the on-screen check by the user pending. Not yet: admission and re-plan on the tracks'
  load (gap B).

### G. Characterisation and CMS
- Radar characterisation from measurements only (RCS, kinematics); the CMS adds behaviour; identity never from the
  radar. **M**. Needs F.
- **Status (13 December 2026): G1-G4 coded and tested** (`7e7f5c1`, `tracking/Tracking_domain_specification.md` section 7):
  radar characterisation (S / Ku RCS, manoeuvre statistic, speed), class probabilities by the provisional CMS (Bayes
  over the target library), behaviour cues (manoeuvre, separation), class on the track label. Not yet: length,
  depolarisation, optics, deception verification, operator classification, a CMS of its own. The on-screen check of
  G4 by the user is pending (progress item SK-G4); RV tracks are characterised DECOY (SK-RVcls, diagnosed, remedy in
  the threat library steps L-1 / L-2).

### H. Calibration as a function
- Today a time share. To decide with the user: does a calibration have a state (age, drift of the phase / amplitude
  errors, degraded sidelobes or pointing if late), can it be deferred under load, is it per face and band.
  **S to M** once framed.
- **Status (14 December 2026)**: not framed yet (progress item SK-D, to do).

### I. Electronic protection in the play
- Jammers appearing and moving, their detection (strobe), burn-through looks with a direction, frequency agility
  against a jammer. **M**. Needs D, B.
- **Status (14 December 2026)**: not started (progress item SK-D, to do); the jammers appearing or moving in the play
  left by gap D are followed here.

### J. Degraded modes
- A face lost or degraded (TRM failures, power cut, nulled face): the plan knows nulled faces for jamming; no failure
  injection in the play. **M**. To frame.
- **Status (14 December 2026)**: not framed yet (progress item SK-D, to do).

### K. Validation of the play
- The play against exact slices at witness instants (+/-10 %, R6), Monte Carlo of the play against the plan's Pmiss.
  **M**. After E-F.
- **Status (14 December 2026)**: to do (progress item SK-K); the real-time model against exact slices is RT-7.

## 4. Proposed order (accepted by the user, 10 December 2026)

| Step | Content | Why first |
|---|---|---|
| 1 | A1 + A2 + A4: re-pointing at transmit time, waveform by actual scan bin, attitude trigger | removes the grossest error; cheap (tables per bin exist) |
| 2 | E: Ku confirmation in the play | first function beyond search; false alarms get rejected |
| 3 | F minimal: initiation, simple filter, updates, losses, face handover | the tracks exist; DI and threat score get fed |
| 4 | B minimal: live accounting, shedding, re-plan triggers | the loads follow what really happens |
| 5 | C: incremental re-plan with warm start | plans follow the geometry within seconds |
| 6 | D, I, H, J, G | environment live, electronic protection, calibration, degraded modes, characterisation |
| 7 | K | validation of the whole play |

Steps 1 to 4 give the skeleton of search + confirmation + tracking with live resources; 5 to 7 bring it to the game.

## 5. What this says about confidence

(Written 10 December 2026. Since then the play confirms in Ku (E), tracks (F), characterises (G), re-points at
transmit time (A), follows the heat and the live allocation (part of B) and plays the real-time model with a live
sky (C, D): see the Status lines of section 3. Calibration, electronic protection, degraded modes, live energy
accounting and the validation of the play are still missing.)

- The **RF physics of one look** is the most mature part (phases 1-3, frozen references, N3 at each change).
- The **plan** is a sizing tool: averages per volume and face at one instant. Its verdict is a statement about that
  instant, not about a mission flown.
- The **play** today is a search simulator on a plan frozen in the ship frame, with a frozen environment. It shows
  detections and false alarms; it does not confirm, track, characterise, calibrate or account energy.
- The **rule-based planner** is measured only against the exact (self-consistency of the model), never against an
  outside reference; its speed gain is x2-4, not enough for real time.
