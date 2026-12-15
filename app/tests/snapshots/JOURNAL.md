# Snapshot journal

One entry per intended refreeze of the test snapshots (`python tests/update_snapshots.py`): what changed in the
model, and the waveform / mode changes it caused in the test missions. Test missions and test values only: these are
not radar requirements or achieved performance.

## 2026-12-10 -- V6.55.1, SINC-d P1 / P2 (the D8 band)

- P1: the D8 band opens only for a volume short of range by structure (least short share above short_struct_min
  0.05; below, lattice aliasing on a body edge). P2: the band is local to each frequency (a plan within
  short_rank_band of its frequency's least share, that frequency within short_rank_band of the overall least), so
  that the instant profile at the exact's frequency keeps the exact's spacing. User 10 December 2026.
- 3459 output values changed (impact report of the N3): mission_veille500 back to its V6.54.0 plan (VEILLE_KV short
  1.8 -> 1.3 %, energy +7.4 % per face, COHE x16 -> x12); mission_environment F1 energy -15.7 % (E_EARTH short
  15.7 -> 18.5 %, range at worst scan 18768 -> 18131 km, waveform set changed); mission_sky_demo +0.03 % at most;
  the 7 other cases unchanged.
- N3 of 10 December 2026 night (53.9 min, other machine): 447 passed, 1 skipped, 3 snapshot cases differing as
  intended; the 10 snapshots refrozen from the N3's cases; reference cases V6.55.1 archived.

## 2026-12-10 -- V6.55.0, SINC-d corrections (D1-D8)

- D7: a relieved volume prices only the false alarms of its own looks (tracking.fa_scale; RELIEVED: none).
- D8: a volume short of range by structure ranks its plans within short_rank_band (0.05) of its least short share
  equal, the cost choosing (optimizer short_rank). User 10 December 2026.
- D1-D6 (fast estimate and fast track cost: eclipse of the S slots, per-face positions, jammer, sky T_sys, filter
  state rounded down, cheapest tenable level, finer grid) and the exact track cost's cheapest tenable level >= asked.
- 5217 output values changed (impact report of the N3): mission_veille500 energy -6.9 % per face (VEILLE_KV short
  1.3 -> 1.8 %, one waveform COHE x12 -> x16); mission_environment F1 energy -24 % (E_EARTH short 12.4 -> 15.7 %,
  range at worst scan 20320 -> 18768 km, waveform set changed); mission_frames F1 Ku time -8 %; small changes in
  sky_demo, redundancy_demo, example; synthetic_mix, target_library, example_csv and model unchanged.
- N3 of 10 December 2026 night (49.2 min, other machine): 446 passed, 6 snapshot cases differing as intended, 1 stale
  test fixed after (instant profile read on the raw mission file); the 10 snapshots refrozen from the N3's cases;
  reference cases V6.55.0 archived.

## 2026-12-09 -- V6.53.8, revisit of a volume relieved in full; tie of the margin reuse

- A volume relieved in full (RELIEVED) gets its in-mission revisit from the volumes that relieve it (the slowest of
  their rr_est_mission_s, its own target when none is found), set by optimizer._mission_totals at every pass, no
  longer inherited from its first plan (a resumed exact calculation lacked the key). User 9 December 2026, option b.
- In the margin reuse (margin._fill), constraints reached together within TIE_REL = 1e-9 (relative) name the limit by
  the first declared (ship energy before the faces' resources), whatever the rounding of the machine; the values are
  unchanged. User 9 December 2026, option b.
- 3 output values changed (impact report of the N3): mission_redundancy_demo B5_LONG rr_est_mission_s 10 -> 5 s (the
  revisit of A5_SHORT, which relieves it); mission_veille500 CONE_D2 limited_by "F2 energy" -> "ship energy" (margin
  reuse and verdict with reuse; the tie of V6.53.7, now fixed). No verdict state, no waveform set changed.
- N3 of 9 December 2026 evening (45.4 min, main PC): 420 passed, 0 failed outside the snapshots; the 10 snapshots
  refrozen from the N3's cases; reference cases V6.53.8 archived.

## 2026-12-09 -- V6.53.7, the fast estimate counts its search positions on the real lattice (RMPv2 B1-e)

- The fast estimate (cost_estimate: path A of allocation_demands, estimate_sector_faces) scales its analytic
  positions w dOmega / cell per owner face and 1-deg bin to the plan's lattice count (cost_estimate.lattice_scale,
  optimizer.positions_table on the sphere_res_deg raster); the track split and the Pfa bucket stay analytic. The
  RF model and the exact calculation are unchanged. User 8-9 December 2026, option a.
- 384 output values changed (impact report of the N3), all under fast_estimate: positions per mission +1.3 %
  (mission_example) to +5.8 % (mission_sky_demo); largest per volume mission_frames HORIZON +21 %,
  mission_redundancy_demo B3_EDGE 1.6 -> 3.7 positions; energy and S time follow, unreachable shares slightly up.
  One label of the exact run: mission_veille500 CONE_D2 limited_by "ship energy" -> "F2 energy" (a tie, loads equal
  to 1e-11). No verdict state, no waveform set changed. The other snapshot changes are last-digit round-off of this
  machine (within 1e-9).
- N3 of 9 December 2026 (59.3 min, second machine): 414 passed, 0 failed outside the snapshots; the 10 snapshots
  refrozen from the N3's cases; reference cases V6.53.7 archived.

## 2026-12-08 -- V6.53.6, no scan bin beyond the scan limit (RMPv2 B1-f-3)

- A search pointing on the scan limit falls in the last 1-deg bin inside the cone, [lim - 1, lim], evaluated at its
  centre like every bin (scanorder.pointing_bins), no longer in a bin beyond the limit: that bin made a 75-80 deg
  report group judged at 76 deg, beyond the Ku scan limit (TEST_MOON_RV_ATTACK S01 NOK: no confirmation mode, 9 track brackets).
  The RF model is unchanged. User 8 December 2026, option b.
- 1314 output values changed (impact report of the N3): mission_veille500 829, mission_redundancy_demo 383,
  mission_environment 47, mission_example 44, mission_sky_demo 11; model and the 4 other missions unchanged.
  VEILLE_KV confirmation mode None -> KU1+7 (back as before B1: the NOK of the B1 refreeze was this same artifact),
  VEILLE_KV range at the worst scan 435 -> 446 km (+2.5 %), Ku times +1 %; energies +0.01 %.
- N3 of 8 December 2026 late evening (55.6 min, the RV exact calculation queued after it): 413 passed, 0 failed
  outside the snapshots; the 10 snapshots refrozen; reference cases V6.53.6 archived.

## 2026-12-08 -- V6.53.5, pointings beyond the scan limit brought back to it (RMPv2 B1-f)

- A search pointing of the scan lattice beyond the scan limit (up to ~0.3 deg: occupancy square of a cell still
  scanned) is moved radially onto the limit, |(u, v)| = sin(limit), every point kept (scanorder.lattice, r_max
  required); it stays in the limit's 1-deg bin, evaluated at the limit as before (scanorder.pointing_theta_deg).
  The RF model is unchanged. User 8 December 2026.
- 252 output values changed (impact report of the N3), all small: mission_redundancy_demo 234 (largest F1 Ku time
  -0.23 %), mission_veille500 12, mission_sky_demo 4, mission_environment 2 (~0.00 %); the 6 other cases and the
  model case unchanged. No verdict state, no waveform set changed.
- N3 of 8 December 2026 evening (46.0 min, main PC): 411 passed, 1 failed, not B1-f:
  test_every_parameter_is_read_by_the_code did not import loop.engine / loop.tables itself (passed or failed with the
  test order in its worker); both imports added, passed alone. The 9 mission snapshots refrozen; reference cases
  V6.53.5 archived.

## 2026-12-08 -- V6.53.4, search positions counted on the real scan lattice (RMPv2 B1)

- The exact calculation counts its search positions on the real scan lattice (core/optimizer.positions_table: the
  pointings of scanorder.lattice per face and 1-deg scan bin, mean over the frame shifts; cells blinded with
  keep <= 0.5 left out as the scan order does; the class count in one lattice, positions_by_class) instead of the
  analytic w dOmega / cell. The RF model is unchanged. User 8 December 2026: in the shared core, RMP follows.
- 19179 output values changed (impact report of the N3). Search time per face up by about 0 to +12 % (mission_example
  F1 S time +9.5 %, mission_example_csv F2 +12 %), ranges at the worst scan up to +4.3 % (the last planned bin now
  sits at the scan limit). Verdict states that moved (as measured in RMPv2 spec 7.1): mission_veille500 VEILLE_KV
  confirmation mode KU1+7 -> none (NOK); mission_sky_demo EARTH range ALERT -> NOK; mission_target_library F1 and F3
  energy OK -> ALERT, T_RV shed at the peak -> ALERT.
- Waveform sets that changed: VEILLE_KV (x16 -> x12 coherent), A2_VEILLE (50 us dropped), SUN / EARTH / MOON (shorter
  pulses added or swapped), T_RV (x24 dropped), T_SHIP (coherent x16-x32 -> non-coherent x6-x8), E_EARTH, E_JAMMED,
  DEEP, ORBIT, HORIZON (one waveform added or swapped each).
- N3 of 8 December 2026 (58.9 min): 406 passed, 5 failed, all tests written for the analytic count, none an error of
  the calculation: test_sky_sector_budget_blinds_and_takes_the_quantile (blinded share within one pointing),
  test_lattice_spacing_threads_through_the_model (1 / s^2 within 2 %, edges), test_online_scheduler_on_a_plan (look
  ids unique, not in the sorted order), test_look_tables_snr_within_tolerance (no probe beyond the scan limit),
  test_instant_profile_prices_the_tracks_by_the_step_3_3_model (read the old snapshot: passes after the refreeze).
  The 5 passed after the fixes and the refreeze; the 9 mission snapshots refrozen; reference cases V6.53.4 archived.

## 2026-12-07 -- V6.53.3, scan order at the plan's 1-deg bins (RMPv2 R1, fix A)

- The scan order (core/scanorder.py, step 4.3 bis) gives each pointing the transmit time of its 1-deg scan bin with
  the bin's own shortened pulse (new sector key scan_tx_by_bin, the plan's time fraction), instead of the 5-deg report
  bin sized at its widest angle. The RF model is unchanged.
- Changed in every mission case: the new key scan_tx_by_bin, the scan frames' frame_tx_s (down to -20 % on
  mission_sky_demo S2, typically -5 to -10 %) and the scheduler timelines that follow (end_s, delays and spreads of
  the order of microseconds), under run/scheduler and run/peak/budgets/scheduler only. No verdict, no waveform, no
  key figure changed; the model case is unchanged.
- N3 of 7 December 2026 (84 min): 408 passed; 2 failed for lack of memory (a measurement ran beside it), both passed
  alone afterwards; the 9 mission snapshots refrozen.

## 2026-10-20 -- review 0.3, batches 1-5

Model changes (radar_model V6.0.13, see its header):
- Aperture derived from the TRSA build-up: emissive area 13.25 -> 13.2496 m2 (ranges -0.0008 %). Exact energy ties
  of the optimiser flipped two waveforms (S03, FWD): N = 24 <-> 32 at 200 us, both at the coherence floor.
- eta_ohmic 0.96 -> 1.0: ranges +2.06 %, search energy about -8 %.
- Gain scan dependence = cos(theta) projection only (exponent 1.1 and V5.4.0 scan-loss law removed): ranges at
  70 deg +9.2 %, at 75 deg +12.2 % -- OPTIMISTIC until step 1.2.
- Clock-jitter term removed (largest change 1e-5 dB).
- K_F 0.5 -> 0.6, RANGE_CRLB_KR 1.3 -> 0.6 (bound x 1.13): no effect on the test missions (detection- or
  angle-driven tracks).
- INTERIM coherent-dwell cap COH_T_MAX_S = 149 ms in the waveform generators (until step 2.2). Waveform sets that
  changed (S search, per sector; "COHE/NONC tau x N, B_tx, dwell"):
  - mission_example / S03:
    before COHE 600us x2 B1 54ms | COHE 800us x2 B1 54.2ms | COHE 200us x24 B1 1227.7ms | COHE 600us x24 B1 1228.1ms
    after  COHE 800us x2 B1 54.2ms | COHE 937.5us x3 B1 107.7ms | NONC 800us x8 B1 374.4ms | NONC 800us x32 B1 1655.3ms
  - mission_veille500 / CONE_D1..D4 (identical):
    before COHE 400us x24 B1 1227.9ms | COHE 400us x32 B1 1654.9ms | COHE 600us x32 B1 1655.1ms
    after  NONC 800us x16 B1 801.4ms | NONC 800us x24 B1 1228.3ms | NONC 937.5us x32 B1 1655.4ms
    confirmation mode KU7 -> KU1+7 (fewer false alarms: no Doppler cells per pulse)
  - mission_synthetic_mix / FWD:
    before COHE 600us x3 B1 80.7ms | COHE 800us x3 B1 80.9ms | COHE 100us x32 B1 1241ms | COHE 200us x24 B1 920.8ms
    after  COHE 600us x3 B1 80.7ms | COHE 800us x3 B1 80.9ms | COHE 937.5us x4 B1 121ms | NONC 800us x8 B1 281ms
  Effect: S search energy 0 to +12 %, Ku time -25 to -88 % (fewer false alarms to confirm).
- core/cost_table.json regenerated (same waveform space as the optimiser).

## 2026-10-20 -- review 0.3, batch 6 (S-band receive chain)

- S-band T_sys derived from its receive chain ([band.S.rx], Friis at the antenna port), "optimised front end" with
  the median estimates: 154.3 K (was the block value 346.5 K). The pre-LNA 0.3 dB left the signal-loss budget (now
  counted once, inside T_sys). Together +3.81 dB: every S range +24.55 %, S search energy about -60 % on the test
  missions, S time about -60 %, Ku time -8 to -36 %.
- Confirmation mode changes: mission_redundancy_demo / A1_TRIM and B4_FINE KU1+7 -> S2.
- Model self-test plausibility bracket of WF-LRS on ST widened to [5000, 9000] km (now 7223 km).
- core/cost_table.json regenerated; it now stores the parameter fingerprint (stale-table alert in the GUI).

## 2026-10-20 -- review 0.3, Ku receive chain and losses

- Ku T_sys derived from [band.Ku.rx] (same Friis formula as S, median of the Ku ranges): 238.7 K (was 400 K).
- Ku V5.6.0 lumped 8 dB (processing only, sec. 5.2.1) replaced by the S posts with Ku values (status D): DSP 2.0,
  CFAR 0.5, calibration 0.8, S_blockage 0.3, TX_chain 0.5 dB, plus polarisation 0.5 dB (was 0): 8.0 -> 4.6 dB.
- Together +5.64 dB: every Ku range +38.4 % (synthetic Ku track 4670 -> 6462 km); Ku time on air -52 to -77 % on the
  test missions, total energy -0.3 to -1.2 %.
- Confirmation mode change: mission_example (json and csv) / S02 KU1+7 -> KU7.
- core/cost_table.json regenerated (fingerprint changed; S content unchanged).

## 2026-10-20 -- review 0.3, TX chain (PA-output convention)

- TRM peak power specified at the PA output (where the PAE is defined). TX_chain derived per component
  ([band.<b>.tx]: harmonic filter, calibration coupler, line; + the circulator shared with the receive chain):
  S 0.3 -> 0.6 dB, Ku 0.5 -> 0.95 dB. Ranges S -1.71 %, Ku -2.56 %.
- Waveform sets changed (discrete choices) in mission_example / S03, mission_veille500 / CONE_D1-D4 and VEILLE_KV,
  mission_redundancy_demo / A4_SEARCH and A5_SHORT. Face energy +7 to +11 %, S time +7 to +22 %, Ku time +8 to +22 %
  on the test missions (E ~ L: +0.3 dB alone is +7 %).
- core/cost_table.json regenerated.

## 2026-10-20 -- review 0.3, S instantaneous bandwidth

- band.S.bi_max_mhz 0 (undefined) -> 200 MHz (digital per-TRM true-time delay in S as in Ku). No mission output
  changed (the S waveform space stops at 75 MHz); only the model snapshot record of the value. cost_table.json rebuilt
  for its fingerprint (content unchanged).

## 2026-10-20 -- review 0.3, Ku TX illumination

- band.Ku.eta_illum_tx 0.88 -> 1.0 (uniform TX, PAs at saturation, as in S; the V5.6.0 taper cut the gain but not
  the radiated power). Ku ranges +3.25 %; Ku time on air -5 to -17 % on the test missions, energy about -0.03 %.
  No confirmation mode change. cost_table.json rebuilt for its fingerprint.

## 2026-10-20 -- review 0.3, S/Ku alignment bias

- confirmation.bias_s_hpbw 0.05 S beamwidth -> confirmation.bias_mrad 1.1 mrad per axis (absolute angle, constant in
  direction cosines; was 1.13 mrad at 2.8 GHz and varied with the S frequency). Confirmation energy -0.14 % at most,
  no mode change. cost_table.json rebuilt for its fingerprint.

## 2026-10-20 -- roadmap step 1.1 (real radiation pattern of the octagonal TRSA array)

Model changes (radar_model V6.1.0, see its header; pattern computed by core/antenna.py, cached in
core/antenna_cache.json):
- TX beam of the uniform octagon 1.035 lambda / D_env (smallest cut) instead of 0.886 (rectangular aperture): search
  positions per face -26.8 % at every frequency (2.8 GHz: 4167 -> 3050).
- RX weighting = circular Taylor nbar 5 fitted on the octagon, per watch volume (rx_sll_db, default -25 dB): eta_rx
  0.88 -> 0.873 at the default (-0.035 dB; design level 29.5 dB, achieved -25.004 dB). Test missions have no rx_sll_db: all use the default.
- RX grid loss 0.42 dB on search looks (digital RX beams every 0.5 RX beamwidth; was 0).
- Together: WF-LRS ranges -2.58 % at every scan angle (ST at 0 deg: 7099 -> 6916 km); energy per position about +12 %
  but 27 % fewer positions: S search energy about -18 % on the test missions, S time -14 to -27 %, Ku time -8 to -40 %
  (fewer false alarms to confirm).
- Angle accuracy = CRLB of the aperture x 1.13 (was 0.5 x HPBW(0.886)): the test missions have no angle-driven track
  (model case only: synthetic Ku TRACK).
- Waveform sets that changed (S search, per sector; "COHE/NONC tau x N, B_tx, dwell"):
  - mission_example (and _csv) / S01: before NONC 100us x1 | COHE 100us x2 | COHE 200us x2;
    after COHE 100us x2 | COHE 200us x2
  - mission_example / S03: before COHE 400us x2 | COHE 800us x2 | NONC 937.5us x4 | NONC 937.5us x8;
    after COHE 400us x2 | COHE 800us x2 | COHE 800us x3 | NONC 800us x12
  - mission_veille500 / CONE_D1..D4: before NONC 800us x6 | NONC 800us x8 | NONC 800us x12;
    after NONC 800us x6 | NONC 600us x12 | NONC 937.5us x12
  - mission_veille500 / VEILLE_KV: before COHE 20us x6 | 50us x6 | 100us x8 | 200us x8;
    after COHE 50us x4 | 50us x6 | 100us x6 | 200us x8
  - mission_synthetic_mix / FWD: before COHE 400us x2 | 600us x2 | 600us x3; after COHE 400us x2 | 600us x2 | 800us x2 |
    800us x3
  - mission_synthetic_mix / KV: before COHE 20us x6 | 50us x4 | 50us x8 | 100us x8; after COHE 50us x4 | 50us x6 |
    100us x6 | 100us x12
  - confirmation mode KU7 -> KU1+7: mission_redundancy_demo / A2_VEILLE, mission_synthetic_mix / FWD
- New snapshot entries: model terms "patterns", "grid_rx_loss_db", "angle_k_tx", "rx_beams_per_position", solve() at
  each RX option.
- core/cost_table.json regenerated (now records the RX option it was built with).

## 2026-10-20 -- roadmap step 1.2 (active mismatch, grating lobes, far sidelobes, polarisation)

Model changes (radar_model V6.2.0, see its header):
- Active mismatch on TX and RX (loss "scan_mismatch" = 2 x per pass): current sheet + WAIM matched at 45 deg (S and
  Ku), combined with the grating-lobe term exp(-g / 0.02), g from the real mean pitch (S 52.4 mm, Ku 10.48 mm).
  Round trip 0.26 dB at broadside, 1.12 dB at 70 deg, 2.11 dB at 75 deg (2.8 GHz); 2.24 dB at 2.85 GHz / 75 deg.
  WF-LRS ranges -1.48 % at broadside, -6.25 % at 70 deg (ST: 6916 -> 6813 km at 0 deg, 4045 -> 3792 km at 70 deg).
- Test missions: energy per face +0.2 to +9.5 %, S time 0 to +19 %, Ku time -6 to +61 % (mission_veille500: longer
  coherent VEILLE_KV dwells -> more Doppler cells -> more false alarms to confirm). No confirmation-mode change.
- Waveform sets that changed (S search, "COHE/NONC tau x N"):
  - mission_example / S03: COHE 400us x2 | 800us x2 | COHE 800us x3 | NONC 800us x12
    -> COHE 400us x2 | 800us x2 | NONC 800us x8 | NONC 800us x24
  - mission_veille500 / CONE_D1..D4: third WF NONC 937.5us x12 -> NONC 800us x16
  - mission_veille500 / VEILLE_KV: COHE 50us x4 | 50us x6 | 100us x6 | 200us x8 -> 50us x4 | 50us x8 | 100us x12 |
    200us x12
  - mission_redundancy_demo / A3_HIBAND: + COHE 100us x3 (4th WF); B3_EDGE: NONC 50us x1 -> 100us x1;
    A5_SHORT: COHE 200us x8 dropped (3 WFs)
  - mission_synthetic_mix / KV: COHE 50us x4 | 50us x6 | 100us x6 | 100us x12 -> 50us x4 | 50us x8 | 100us x8 | 100us x12
- New outputs: far sidelobes / visible sidelobe vs scan (TRSA gap lobes), RX option held up to (deg), max mismatch per
  sector, step-1.2 flags (mission_example S03: Ku RX -25 dB held only up to 61 deg at 14.0 GHz), pol_purity.
- core/cost_table.json regenerated.
- Same step, user decision after the gap-lobe finding: aperture.trsa_gap_m 2 mm -> 0.5 mm. Everything derived follows
  (total area 13.4368 -> 13.2964 m2, fill 99.65 %, envelope 4.190 -> 4.1675 m, mean pitch S 52.1 / Ku 10.42 mm,
  pattern cache recomputed): positions -1.14 %, ranges unchanged (emissive area unchanged; -0.002 %), energy per face
  0 to -4.9 %, S time 0 to -1.4 %, Ku time -0.1 to -1.1 %. No waveform-set or confirmation-mode change. Gap lobes
  Ku -16.6 -> -25.3 dB: S options held over the whole sector, Ku -25 dB everywhere (no more step-1.2 flag in the
  test missions); Ku -30 / -35 dB held to 68.5 / 58.5 deg at 14.25 GHz. Mismatch at 2.9 GHz / 75 deg 4.1 -> 1.8 dB.

## 2026-10-20 -- roadmap step 1.3 (TRM and transmit chain, GaN-on-diamond with microchannel cooling)

Model changes (radar_model V6.3.0, see its header):
- ELECTRICAL face budget: P_elec x CHAIN_EFF for transmission, each look costs RF / PAE(band, pulse, duty);
  PAE S 0.80 / Ku 0.65 at duty 0.10 (was 0.75 shared), edges 0.2 / 0.1 us, duty derating 0.05 / 0.08.
- TRM buffer S 5 -> 25 J, Ku 0 -> 1.2 J, max fraction 0.5 -> 0.2: tau_max S 937.5 us -> 2.0 ms, Ku 2.08 ms;
  WF-LRS buffer droop 0.24 -> 0.04 dB: WF-LRS ranges +1.12 % (ST 6813 -> 6890 km at 0 deg). duty_max 0.65 on trains.
- Test missions: energy per face -5 to -26 % (PAE S, lower droop, 2 ms pulses), S time -20 to +66 %, Ku time -48 to
  +80 % (Ku PAE 0.65, duty ceiling 0.25 -> 0.65 opens denser Ku looks). Confirmation mode KU7 -> KU1+7:
  mission_example (and _csv) / S02, mission_synthetic_mix / KV.
- Waveform sets that changed (S search, "COHE/NONC tau x N"): the new 2 ms pulse (1999.8 us) is used by
  mission_example / S03 (NONC 800us x1 | NONC 2ms x1 | COHE 2ms x2 | NONC 2ms x6), mission_veille500 / CONE_D1..D4
  (COHE 2ms x2 | COHE 2ms x3 | NONC 2ms x4, were NONC 600-800us x6..x16) and mission_synthetic_mix / FWD; single
  pulses for mission_example / S01 (NONC 200us x1 | 400us x1, were COHE x2); shorter coherent trains for S02,
  VEILLE_KV, A5_SHORT, KV; A2_VEILLE, B5_LONG and A3_HIBAND drop one waveform.
- New outputs: PAE per waveform, electrical average power, TRM heat in solve(); face heat (kW, kW/m2) in the
  optimiser (search) and the tracking budget (search + confirmation + AT).
- Optimistic until 3.1: the PAE is kept under power back-off (power scale, Ku look back-off). Until 2.1: blind range
  of the 2 ms pulses (300 km) and eclipsing at high duty not checked.
- core/cost_table.json regenerated (energies now electrical).

## 2026-10-20 -- roadmap step 1.4 (the band)

Model changes (radar_model V6.4.0, see its header):
- Edge derating per band: core band in GHz (S 2.74-2.86, Ku 13.7-14.3), raised cosine to the usable edges, 0.5 dB
  at the edges (was 1.5 dB, core = band minus 1/6), total loss averaged over the occupied spectrum f +/- B/2.
- Spectrum occupancy: a signal must fit in the usable band; frequencies outside the band are skipped by the
  optimiser. True-time delay explicit (digital per TRM); S instantaneous bandwidth 200 MHz confirmed; scan limits kept.
- Test missions: the optimiser keeps 2.8 GHz (core band, no edge loss), so ranges and waveforms barely move: energy
  per face 0 to -1.5 %, S time -2.0 to +0.5 %, Ku time 0 to -7 %.
- mission_redundancy_demo / A3_HIBAND forces freq_ghz_candidates [2.9] (the upper band edge): no signal fits there any
  more, the sector is now NO_WAVEFORM ("no playable waveform in the search space"). Kept as is (it now exercises that
  path); move it inside the band (e.g. 2.86 GHz) if a playable high-band sector is wanted.
- core/cost_table.json regenerated.

## 2026-10-21 -- roadmap step 1.5 (the receive chain)

Model changes (radar_model V6.5.0, see its header; optimistic end of every range, user):
- Cold-sky T_sys: t_ant_k S 10 -> 3.2 K, Ku 5 -> 2.8 K; ADC noise figure derived from the converter (13 ENOB,
  +10 dBm, 250 Msps: 20.0 dB, was 27.5 dB entered). T_sys S 154.3 -> 144.5 K, Ku 238.7 -> 230.8 K.
- Polarisation: the 0.5 dB placeholder replaced by the GLRT loss SNR_req(n + 1) - SNR_req(n) (0.54 dB on one
  coherent sample, 0.06 dB on the 24 noncoherent pulses of WF-LRS), 0.05 dB on TRACK looks.
- Together WF-LRS ranges +4.28 % (ST 6890 -> 7185 km at 0 deg).
- Missions: sky noise by direction (core/sky.py). Without a galactic frame (every test mission but the new one) the
  worst-case galactic rise is applied everywhere: +7.5 K in S, budget T_sys 152.1 K (+0.22 dB over the cold sky);
  so the mission ranges move only +0.1 to +2.4 %, face energy -0.6 to -1.1 %, S time 0 to -11 %, Ku time 0 to -9 %.
- Waveform sets that changed: mission_veille500 / CONE_D1..D4, second waveform COHE 2ms x3 -> NONC 2ms x3 (the GLRT
  loss is smaller on noncoherent trains).
- New test mission mission_sky_demo.json (Sun, Moon, Earth limb, galactic frame): blinded positions, budget quantile,
  Ku sky, AT bracket below the Ku saturation range.
- New outputs: sector "sky" (S) and tracking "ku_sky" summaries, ADC saturation ranges, rx_deaf_us per waveform, the
  isolation matrix and the scheduler rules (sync per band, S harmonic in the Ku channel).
- core/antenna_cache.json rebuilt (ALGO_VERSION 5: azimuthal-mean pattern profiles); core/cost_table.json regenerated
  (fast estimate: cold sky, the sky noise is not in it).

## 2026-10-21 -- roadmap step 2.1 (parametric waveforms)

Model changes (radar_model V6.6.0, see its header; optimistic end of every range, user):
- Former DSP 2.0 dB split: finite_precision 0.3 + straddle 0.7 (lump until 2.2) + a COMPUTED loss "compression":
  NLFM 0.1 dB while f_d,max / B <= 2 %, else LFM with a Taylor nbar 5 receive weighting at the volume's sidelobe
  option (0.41 / 0.68 / 0.93 dB at -25 / -30 / -35 dB) + Doppler loss on the ridge. In S at 75 MHz every look is NLFM:
  -0.9 dB of losses, WF-LRS ranges +5.32 % (ST 7185 -> 7567 km).
- k_r from the weighted spectrum (0.70 at -25 dB); physical range resolution (x1.18 at -25 dB): the default 2 m
  needs 89 MHz, so every sector asking 2 m is flagged "range resolution not met" (2.37 m at 75 MHz) until 3.1.
- Blind range c (tau + recovery) / 2 <= range_min_km (default 10 % of range_km), unambiguous PRI >= 2R/c + tau +
  recovery (no self-eclipsing), staggered ambiguous trains (Ku looks at long range) with the mean eclipsing loss.
- Test missions: energy per face -22 to +6 % (losses -0.9 dB; +6 % on one face of mission_sky_demo), S time -7 to -50 %, Ku time -42 to +53 % (eclipsing of
  the ambiguous Ku trains vs the lower losses). Short-range sectors lose their long pulses (S02 100 -> 50 us, B3_EDGE,
  S01 adds a 100 us waveform); mission_redundancy_demo / B2_AUTOPROT (20 km) is now NO_WAVEFORM: the shortest pulse of
  the search space (20 us) leaves 3 km blind, above its default range_min_km of 2 km (kept: exercises the path;
  shorter pulses belong to the search space of step 3.1).
- New outputs per waveform / look: modulation, resolution, k_r, blind range, staggering, cells crossed in the pulse,
  velocity filters for 1 dB, range-Doppler coupling, AM/PM drift, Doppler ambiguity.
- core/cost_table.json regenerated.

## 2026-10-21 -- roadmap step 2.2 (processing)

Model changes (radar_model V6.7.0, see its header; optimistic end of every range, user):
- Lumps replaced by computed losses: straddle 0.7 dB -> range 0.05 dB (x4 grid) + Doppler 0.07 dB (x4 padding, coherent
  blocks only); CFAR 0.5 dB -> CA-CFAR 0.04 dB (1024 cells); migration 1.0 dB -> mean velocity-bank loss (1 dB at half
  a step) + 0.1 dB residual. WF-LRS: losses 7.00 -> 5.34 dB, ranges +10.0 % (ST 7567 -> 8325 km).
- Coherent blocks of optimal length (no cap, no eta_min floor); provisional target t0 0.25 s; LO phase noise and
  platform motion (negligible). Optimiser and Ku look generators keep their former waveform spaces without the cap.
- False alarms on independent cells: range from range_min x Doppler cells of a block x velocity hypotheses x angle
  cells (0.85 per position). Trains now need velocity banks of 50 to 535 hypotheses: their false alarms, hence the Ku
  confirmation looks, grow accordingly; the search optimiser does not see that cost when it picks its waveforms.
- Test missions: S energy per face -20 to -36 %, S time -14 to -50 %, but Ku time -53 % to x300 (velocity banks of the
  trains: mission_veille500 x30, mission_sky_demo up to x300 on one face, 0.25 of Ku time); most sectors switch to
  single pulses (labelled COHE, equivalent for N = 1); confirmation modes KU1+7 -> KU7 on several sectors.
- New outputs: coherent blocks, pulses per block, velocity hypotheses per waveform; Doppler floor.
- core/cost_table.json regenerated.

## 2026-10-21 -- roadmap step 2.3 (detection criterion)

Model changes (radar_model V6.8.0, see its header):
- Exact detection laws, Swerling 0-4, any Pfa (core/detection.py); Shnidman kept as a cross-check (within 0.3 dB).
- Pd of a look averaged over the random position of the target (search lattice cell and RX lattice with the real
  patterns, range / Doppler straddle, velocity-filter offset): one loss 'positions' replaces grid_tx, grid_rx,
  straddle_range, straddle_doppler and the bank's mean loss in the budget.
- Search criterion: detection.pd 0.9 = CUMULATIVE probability reached at range_km over the looks of a target closing
  at v_close_max, spaced v x RR (q = v RR / R), phase averaged, no cap on the looks counted (Pd > 0.001).
- False alarms: 'fa_rate' mode, 10 per sector and revisit (Pfa per cell 1e-11 to 1e-7 on the test missions).
- Search lattice 1.04 -> 1.4 TX beamwidths (lattice shifted every frame: scheduler rule).
- WF-LRS benchmark (CLI, single look, no criterion parameters): ranges -10.2 % (positions loss 4.6 dB with the
  wider lattice at Pd 0.9 on one look; ST 8325 -> 7479 km).
- Test missions, two regimes: sectors with q << 1 (long range, e.g. 8000 km / 120 s / 5 km/s: q = 0.075, tens of
  looks) need far less energy: -69 to -96 % per face; the anti-RV sectors (500 km, RR 20 s, 25 km/s: q = 1, the
  target covers the whole required range between two looks) need more: +280 to +305 % on the faces they dominate
  (mission_veille500, mission_synthetic_mix). Ku time mostly -80 to -99 % (10 false alarms per revisit instead of
  hundreds), +1000 % on one face of mission_example_csv. Many confirmation modes change (KU7 -> KU1+7 or S2).
- core/cost_table.json regenerated (fast estimate: still single look at detection.pfa, see the renvoi to 5.5).

## 2026-10-22 -- roadmap step 2.4 (target models)

Model changes (radar_model V6.9.0, see its header; target classes are CLASS MEANS, user):
- Target library [targets.*] (schema checked at load, classes added in the file only): ST (reference), GENERIC
  (completes a sector naming no class), RV, SHIP, DEBRIS, DECOY; sector key target_type with overrides.
- T0 = lambda / (2 L omega) per class and band in the coherence loss (was the provisional t0 0.25 s); fluctuation as a
  Gamma shape (declared case, or family x min(n, 1 + T_obs / T0)) x the polarisation diversity (1 + rho)^2 / (1 + rho^2);
  cross-polar energy collected: loss target_depolarisation -10 log(1 + rho); acceleration loss / bank (multiplies the
  velocity hypotheses); RV seeker optics (frontal RCS 1.27 m2 in S, 13.8 m2 in Ku); SHIP frontal RCS 300 m2 (was the
  lateral 3000 m2). Outputs: masking envelopes, OS-CFAR option, alert below 3 T0.
- WF-LRS benchmark (CLI, reference classes): ST 7479 -> 8743 km (+16.9 %: SW1/2 with 1.2 independent samples over the
  dwell, diversity x1.2, cross-polar energy -0.41 dB); RV 806 -> 1801 km (+123 %: optics); SHIP 9843 -> 8089 km (-17.8 %:
  frontal RCS).
- Test missions (sectors without class: their RCS / Swerling, GENERIC for the rest, i.e. -10 dB depolarisation, T0
  1.0 s in S / 0.2 s in Ku, 1 g): ranges +0.4 to +5 % at the same power, face energy -5 to -24 % (mission_synthetic_mix
  F3 -50 %), S time 0 to -28 %, Ku time +3 to -35 %. No confirmation-mode change.
- Waveform sets that changed: mission_example / S03 (third WF 600 -> 400 us), mission_veille500 / VEILLE_KV and
  mission_synthetic_mix / KV (shorter coherent trains added), mission_redundancy_demo / B5_LONG (+ a 20 us x 8 beams WF),
  mission_sky_demo / SUN (drops its 600 us x2 train) and EARTH (third WF 800 -> 600 us x6).
- New test mission mission_target_library.json (RV, RV with eta_r 1 override, SHIP, DEBRIS, DECOY sectors).
- core/cost_table.json regenerated (GENERIC SW1, see the renvoi to 5.5).

## 2026-10-22 -- roadmap step 2.5 (environment)

Model changes (radar_model V6.10.0, core/environment.py wired in optimizer.sector_sky; environment values are medians):
- Ship structure as primitives in [ship] (also the 3D view): masking by the blocked fraction of the aperture tube
  (none of the owned directions is blocked with the 25 deg tilt; the radiator wings are never seen), hull noise
  through the far sidelobes (negligible: test missions move below 1e-6 relative).
- Surfaces ([sky.surface], constant gamma): shadow, sidelobe clutter on the iso-range ring as noise (clutter-limited
  positions blinded), Doppler rejection when the sky gives the surface's closing band, main-lobe ADC alert.
- Jammers ([jammers.*] class means): stand-off ones in the mission sky (noise through the RX pattern, 40 dB sidelobe
  nulling x 8 per face), self-protection ones by sector (burn-through output). Objects to confirm (objects_per_rr),
  Faraday rotation output, GO-CFAR option and limb flag.
- mission_sky_demo / EARTH (Earth seen from low orbit, angular radius 60 deg): sidelobe clutter of the Earth ring at
  the sector range: budget T_sys 255 -> 998 K, 19.8 % of the positions clutter-limited (blinded), faces F3 / F4 energy
  +168 / +160 %, S time +140 / +137 %, Ku time +57 %; waveform set: longer coherent trains (COHE 800us x4 / x8 / x12 /
  x24). Every other test mission: no key figure changed.
- New test mission mission_environment.json (Earth and Moon surfaces, two stand-off jammers, an RV with SPJ_RV,
  objects and Faraday inputs). New derived file core/structure_cache.npz.
- core/cost_table.json regenerated (fingerprint: new parameters; the fast estimate has no environment, see 5.5).

## 2026-10-22 -- ship geometry: the 3D model (radar_model V6.10.1)

Model changes (see the header of core/radar_model.py):
- The low-poly 3D model assets/models/LP_NISO.obj replaces the [ship] primitives (masking, structure noise, element
  positions, 3D view; user). Length 149.46 m (was 136.4), width 74.68 m (was 76.5), hull diameter 17.22 m (was 16.8),
  aperture centres 5.248 m from the axis (was 4.926), all taken from the model; load-time checks of the dimensions and
  of the four apertures (on the panel front faces, normal at the 25 deg tilt).
- Model case: blocked cells per face 735 -> 621, structure directions seen from the arrays about 310 -> 335 (hull only,
  e T 2.9 K); still no owned direction blocked and the radiator wings never seen.
- Test missions: structure noise through the far sidelobes only, every key figure within 0.01 %; no waveform or
  confirmation-mode change. core/structure_cache.npz rebuilt; core/cost_table.json regenerated (parameter fingerprint).

## 2026-10-22 -- frames of the volumes and navigation message (radar_model V6.11.0, roadmap step 3.0)

Model changes (see the header of core/radar_model.py): core/frames.py turns the volumes and the sky into the ship
frame with the mission navigation (global key nav, sector key frame, sky key frame) before any computation.
- Existing test missions: no frame key, so no change; their snapshots were NOT refrozen (pytest confirms them).
- New test mission mission_frames.json (LEO 400 km, ship pointed nadir, one sector per frame, inertial sky):
  snapshot frozen alone (python tests/update_snapshots.py mission_frames).
- core/cost_table.json unchanged (tool.frames is outside the fingerprint of the derived files).

## 2026-10-22 -- step 3.1 pass P1: S frequency grid (radar_model V6.11.1)

Model changes (see the header of core/radar_model.py): S centre frequencies derived from the band (5 MHz step, the
signal inside the band and outside spectrum_exclusions_ghz), two-pass search (20 MHz then 5 MHz), deterministic tie
breaking (snapped costs, secondary key), exact cache of detection.required_snr_db.
- Test mission change: mission_redundancy_demo / A3_HIBAND forced 2.9 -> 2.86 GHz (no signal fits at 2.9 GHz; the
  forced frequency is now checked at load). It is now OK (3 waveforms, 15 % unscanned at the 70 deg limit).
- Frequencies leave 2.80 GHz (e.g. mission_example 2.825 / 2.785 / 2.825 GHz): ranges and face loads within about
  +/-2 %; mission_sky_demo face loads -11 to -14 % (frequency away from the Sun's worst rise), mission_frames up to
  -8 %. Waveform sets changed: VEILLE_KV (pulse counts), B5_LONG, SUN, EARTH, HORIZON, AXIS (one pulse length).
- core/cost_table.json regenerated (tool.optimizer settings changed: fingerprint). Model case unchanged.

## 2026-10-22 -- step 3.1: S band widened to 2.60-2.93 GHz (radar_model V6.11.2)

Values only (user W1-W7): usable 2.70-2.90 -> 2.60-2.93 GHz, core 2.74-2.86 -> 2.66-2.88 GHz, edge loss 0.5 -> 1.0 dB.
- Model case: 204 values (edge-loss checks, the far-sidelobe visible region follows the band top, antenna cache rebuilt).
- Test missions: face loads within about +/-1 % except mission_sky_demo faces 3-4 (-13 to -14 %, EARTH sector:
  frequency farther from the worst rise) and mission_frames face 4 (-2.7 %). Waveform sets changed: S03, A5_SHORT,
  EARTH, ORBIT (one pulse length or count).
- core/cost_table.json regenerated (band values changed). 153 tests pass (2 min 19 s in parallel).

## 2026-10-22 -- step 3.1 pass P2: S waveform space (radar_model V6.11.3)

Pulses 5 us to 2.0 ms (13 values), bandwidths 10-200 MHz, frequency agility on noncoherent trains, exact pruning of
dominated candidates. Most test sectors now pick one 5 us pulse at 100 MHz (default 2 m resolution); B2_AUTOPROT
(test sector, 20 km) gets a waveform; agility not chosen on the test missions. Impact report not run (token budget);
snapshots refrozen, core/cost_table.json regenerated. 157 tests pass, 7 min 06 s in parallel (budget 3 min exceeded:
accelerations X1, X2, X3, X5 decided for the next pass).

## 2026-10-22 -- step 3.1: runtime X1, X2, X3, X5 (radar_model V6.11.4)

walk_loss_db in closed form (sine integral): values move by < 2e-5 dB, so the snapshots of the model case and of the
missions with migration losses were refrozen; no waveform or decision is meant to change. X1, X3, X5 change no value.
core/cost_table.json regenerated.

## 2026-10-23 -- step 3.1 pass P3: S TX multibeam (radar_model V6.11.5)

Multibeam modes (phase-only superposition 0.4 / 0.6 / 0.8 dB, aperture partition halves / quadrants on their own
lattice, time multiplex modelled but not searched) replace the l8_db / p law; "no excess energy" now shortens the
pulse (PAE of the shortened pulse, floor tau B >= 1) instead of scaling the power. Impact report (5467 values):
- Model case: WF-LRS (4-beam superposition) range -0.50 % (loss 0.6 dB, was 0.51 dB with the old law).
- Test missions: S time on air -13 to -99 % per face (the shortened pulse saves time too), face energy 0 to +3.8 %
  (lower PAE of the shortened pulse; mission_example_csv F1 +3.8 %, mission_example F1 +1.2 %, others < 0.4 %).
  Range at worst scan (full pulse) -10 to -28 % on several sectors: shorter pulses now suffice, still above the
  requirement. The partition is chosen on the short-range test sectors (A1/B1_TRIM, B2_AUTOPROT, A3_HIBAND,
  B3_EDGE, A4_SEARCH, B4_FINE, B5_LONG, SHIPW: PARTx2h / PARTx4): it spreads the fixed cost of a pulse (edge time,
  1 / B floor) over 3.7 or 13.7 positions. Superposition never chosen; the other sectors keep one beam, some with a
  different pulse length (S01, A2_VEILLE, PROT, T_SHIP).
- Output key power_scale renamed pulse_scale; wf dicts gain tx_mode, tx_cut, positions_per_dwell,
  rx_beams_per_position. core/cost_table.json regenerated (infeasible cells unchanged, 1000; median energy +0.4 %).

## 2026-10-23 -- step 3.1 pass P4: environment per waveform (radar_model V6.11.6)

S sidelobe clutter per candidate and per 1-deg bin (TX beam incl. partition sub-apertures, range cell c / 2B, coherent
blocks, progressive Doppler rejection, Pd averaged over the target velocities), out of the S T_sys budget; Taylor
-30 / -40 dB Doppler weightings offered where a surface with a known closing speed clutters a sector; requirement
brought back to d - 10 km in front of a surface (classes rounded up on 5 % of the range); self-protection jammer in
the range (exact quadratic). Plan rule R4 b: with no candidate reaching the range, the longest reach wins before the
cost. Impact report run before R4; it ran every mission in one process and so carried the cache defect below for
mission_sky_demo and mission_frames: the figures here are read from the corrected snapshots (key figures, P3 -> P4).
- Missions without surfaces or self-protection jammer: no key figure changes (new output key only: doppler_window_db
  of the waveforms).
- Sectors that see a surface: the S T_sys budget loses the clutter (mission_sky_demo EARTH 686 -> 255 K,
  mission_frames ORBIT 244 -> 148 K, HORIZON 434 -> 149 K, mission_environment E_EARTH 488 -> 440 K); the clutter is
  now paid per waveform and per bin, at the bin quantile (stricter near the limb than the former sector quantile).
  mission_frames faces -7 to -48 %; mission_sky_demo face 3 -9 %, face 4 +45 %; mission_environment face 1 x5.9
  (E_EARTH: long noncoherent trains near the limb; some bins switch to noncoherent trains, the clutter over M blocks).
- E_RV_SPJ (SPJ_RV in the range): no candidate reaches 500 km (104 km at best, broadside). Before R4 the plan took
  the cheapest all-short candidate (about 1 km); with R4 b alone the longest reach, coherent 200 us x 32, 68 km, at
  full power on 582 positions (face 2 at 124 % of its energy). Final rule R5 b (user): a sector whose requirement the
  self-protection jammer puts out of the search's reach is planned against the noise alone and flagged (the search
  gives the jamming axis, the scheduler points a Ku burn-through search, step 4.3): E_RV_SPJ back to 20 / 50 us,
  511 to 542 km against the noise, its P3 face cost.
- Cache defect found while refreezing: in a long process the S surface data could be dropped when the sky-summary
  cache was cleared on insertion (clutter then ignored for that sector); fixed before the final snapshots
  (test_surface_data_survive_a_full_sky_cache).
- core/cost_table.json regenerated (parameter fingerprint; no surface in its grid).

## 2026-10-23 -- step 3.1 pass P5, intermediate state (radar_model V6.11.7): snapshots NOT refrozen

Sky refinement near hot sources and the search lattice spacing per sector (1.3 to 2.0, exact search). By the test
rhythm decided on 23 October 2026 (full suite, impact report and snapshots every second pass), the snapshots of P4
are kept: test_snapshots fails until P6 refreezes them. Spot checks (not frozen): mission_example sectors choose
1.6 / 1.5 / 1.6 with the 1.3-1.6 range (the range was then widened to 2.0); mission_example runs in about 2 min 20 in
parallel on the laptop (71 s before P5).

Same day, still P5 (V6.11.7, snapshots NOT refrozen): rotation test D7 settled by the user (option 3): every
refined cell split into 8 x 8 points (tool.sky.refine_subsamples = 8), each blinded or not and counted on its own
in the budget quantile; cells scanned for the share left (positions count it). Measured at the test angles 0.37 /
1.13 deg: budget 0.15 / 0.81 %, blinded 0.16 / 0.40 % (per-cell values: 1.05 / 0.92 % and 0.70 / 1.41 %); drift
1.4 % at 2.9 deg (open point o). Snapshots will move at P6 near hot sources (sky_demo, frames, environment).

## 2026-10-23 -- step 3.1 pass P6 (radar_model V6.11.7): snapshots refrozen (P5 + P6)

Causes: P5 sky refinement (refined cells evaluated one by one, then split into 8 x 8 points, each blinded or not and
counted on its own in the budget quantile; option 3, user) and the search lattice spacing chosen per sector among
1.3 to 2.0 (E7 a). The runtime changes of the same day (caches A1-A5, look cut-off, Numba sums of the body noise) do
not move any output (mission_example identical to the character; mission_sky_demo Numba vs NumPy within 1e-9).
cost_table.json regenerated (parameter fingerprint). 4966 output values differ; the model case does not change
at the 1e-9 tolerance (model.json is rewritten with last-digit, ~1e-16, changes of the confirmation tables: the
looks left out before the interpolation (A2) change the grouping of the product, not its value).
Test values only, not radar performance. Main moves:
- mission_sky_demo EARTH: range at worst scan 1748 -> 1018 km (-42 %), positions short of range 0.3 -> 0.8 % (still
  under short_tol 1 %), blinded 14.48 -> 15.59 %, F3 energy +17 %: the 8 x 8 split along the Earth limb with the
  per-sector spacing; the plan now accepts a few more short positions at the worst scan (believed, not verified).
  SUN budget T_sys 379.5 -> 370.8 K, blinded 1.094 -> 0.978 %. MOON confirmation mode KU1+7 -> S2 (F2 Ku time -75 %).
- Waveform sets move in every mission with the per-sector spacing (e.g. mission_example S03 400/1000 us -> 600/1500 us;
  mission_redundancy_demo B5_LONG three waveforms -> one; mission_synthetic_mix SHIPW partition x2h -> x4). Face
  energy and time change by -98 % (an almost idle face of mission_redundancy_demo) to +17 %.
- Ranges at worst scan move by -13 % to +22 % outside EARTH (the cheapest plan per spacing, not a longer reach).
Case times (P6 script, one computation for the report and the freeze, frequencies in parallel): model 4 s,
mission_example 245 s, _csv 51 s, veille500 155 s, redundancy_demo 589 s, synthetic_mix 259 s, sky_demo 278 s,
target_library 251 s, environment 285 s, frames 835 s (49 min in all).

## 2026-10-25 -- step 3.2 closed (passes Q1-Q6): Ku confirmation rebuilt + speed-ups (radar_model V6.13.0)

Causes, cumulated since the P6 refreeze of 2026-10-23: step 3.2 Q1-Q5 (V6.12.0: Ku frequency per sector, Ku look
space, cluster modes, S2 touch as an S CONFIRM waveform, Gamma statistics, jammer and clutter per Ku look); Q6 exact
speed-ups E1-E4 (V6.12.1, solve() split, bit-identical on 129 024 calls of mission_example against V6.12.0); the
approximations chosen by the user once the absolute-precision rule was removed (V6.13.0): A1 position-loss laws
rounded to 0.02 dB, A2 cumulative inversion to 1e-3 dB, A4 cached pol loss (exact), A5 lattice spacing searched at the
frequency kept, A6 / A8 three S / Ku centres in a quiet spectrum, A9 S2 margins 0.05 dB / 16 quantiles / 8 GH nodes.
cost_table.json regenerated. 13 178 output values differ. Test values only, not radar performance. Main moves:
- Ku time per face -75 to -100 % in most missions (the 3.2 look space: shortened, cheaper Ku looks).
- Confirmation mode S2 -> KU1+7 in S01 (mission_example and _csv), A2_VEILLE, A5_SHORT, MOON, T_RV_RETRO;
  T_DEBRIS KU7 -> KU1+7; EARTH KU1+7 -> none admissible. Checked on mission_example: the three modes load the
  mission equally to 1e-4 (0.0119); with the S2 tolerance back at 0.01 dB S01 stays KU1+7: ties, not a bias.
- mission_veille500 VEILLE_KV: S energy and time of every face +9.1 %, 2.765 -> 2.77 GHz, positions short of range
  0.3 -> 0.6 % (same short_tol tier), waveforms NONC x8/x16 -> COHE x12/x24. Probably A6 (2.765 GHz no longer
  evaluated in a quiet spectrum, not verified against V6.12): the frequency is not flat for this sector. To revisit.
- mission_sky_demo EARTH: 2.76 -> 2.695 GHz, energy -5.1 % (the two-pass search had missed it), range at worst scan
  1018 -> 1334 km; mission_redundancy_demo A1_TRIM range at worst scan +17.5 %.
- Model case: WF-LRS ranges +0.01 % (A1 / A2 order); fast estimate 0.01-0.1 %.
Case times (first N3 with the progress bar, each case once in its own process, at most 8 workers): model 0.2 min,
mission_example 0.9, _csv 0.6, veille500 0.7, redundancy_demo 1.8, synthetic_mix 1.0, sky_demo 1.3, target_library
1.2, environment 3.6, frames 2.7; cost table 1.9; test suite 2.7 (178 passed); whole N3 18.7 min (was 49 min of
cases + over an hour of tests).

## 2026-10-25 -- step 3.3 coded: active-tracking model (radar_model V6.14.0)

Causes: core/trackmodel.py (steady-state Singer Kalman per axis, requirements turned into measurement errors, floors,
Markov loss chain, initiation, discrimination); track looks pointed at the prediction (pointing loss law), Pd
tracking.pd_update, velocity / acceleration banks of the predicted errors, range-Doppler coupling residual; AT cost
averaged over 8 ranges of each bracket, single look or 7-beam sequential cluster, initiation and re-initiation
costs; attenuator; new outputs per bracket (period held / alert, predicted and filtered accuracies, pointing, loss,
initiation), discrimination per sector, false tracks, class separability. cost_table.json regenerated. 416 output
values differ. Test values only, not radar performance. Main moves:
- No S search output changes. Model case: TRACK looks now bank over the class acceleration (104 values).
- mission_synthetic_mix: Ku time of the faces x3 to x3.8 (AT brackets KV 0-250 km and 250-500 km: pointing loss 0.16
  and 0.40 HPBW, velocity banks, initiation), face energy +0.03 %; both periods held; loss per update 0.0014 / 0.0072.
- mission_target_library T_DECOY 200-600 km: Ku time +7 to +9 %, 32 initiation looks (unpowered target, low process
  noise, transverse velocity unknown at hand-over), period held.
- mission_sky_demo MOON 5-1000 km: F2 energy +0.12 %, period held.
- Separability of every class pair ~1 (class means without RCS spread: optimistic, renvoi 5.1).
Case times: model 0.2 min, mission_example 1.0, _csv 0.6, veille500 0.7, redundancy_demo 1.9, synthetic_mix 1.4,
sky_demo 1.4, target_library 1.3, environment 3.7, frames ~2.7; cost table 1.9; test suite 3.9 (190 passed); N3 21.0 min.

## 2026-10-25 -- step 3.4: array errors and in-flight calibration (radar_model V6.15.0)

Causes: the lumped 'calibration' loss (0.5 dB S, 0.8 dB Ku) is replaced by the Ruze loss of the residual array errors
at the end of a calibration interval, TX and RX (about 0.006 dB in both bands: random 1 deg / 0.1 dB per TRM,
0.5 deg / 0.05 dB per TRSA, drift 0.1 deg/min / 0.01 dB/min over 300 s); every face spends 3.3e-5 of its S time and
1.7e-4 of its Ku time on calibration (10 ms / 50 ms every 300 s); new outputs array_errors, calibration_*_time.
cost_table.json regenerated. 5225 output values differ. Test values only, not radar performance. Main moves:
- Model case: WF-LRS ranges +2.89 % (0.5 dB). S search energy and time of the faces -7 to -14 % in the missions;
  ranges at worst scan about +2.9 % where the waveform is unchanged.
- Ku time of the faces: the calibration (1.7e-4) now dominates the small confirmation / tracking Ku times of the test
  missions (x40 to x4000); idle faces show the calibration load only (binding resource: Ku time on air).
- mission_redundancy_demo: A1_TRIM, B1_TRIM, A2_VEILLE, B3_EDGE drop their longest pulse (the budget no longer needs
  it): range at worst scan -13 to -18 % (still above the requirement), energy down.
- mission_veille500 VEILLE_KV: positions short of range 0.6 -> 0.3 %, energy -10.7 %.
The self-test hand derivation now computes the Ruze loss from the file instead of the former 0.5 dB.
N3: 20.5 min, 190 passed; the snapshot tests and the self-test (hand derivation) failed before the fix and the
intended refreeze.

## 2026-10-25 -- step 4.1: electrical power (radar_model V6.16.0)

Causes: faces share the 8 MW ship budget (energy load = bus draw / cap); always-on consumption 106.9 kW per face
replaces overhead_frac 3 % (CHAIN_EFF 0.945, reference TX power 1.784 MW instead of 1.834); TRM supply check (68 Ku
looks removed, no S waveform); face storage checks and contiguous-transmission scheduler rule. 1361 output values
differ; no S waveform set changes. Face energy loads rise (always-on ~5.7 % of a 2 MW cap; idle faces now show it).
N3 22.2 min: 194 passed; snapshot tests and test_tracking_loads_add_up (calibration time, new energy load) failed
before the fix and the refreeze.

## 2026-10-25 -- step 4.2: thermal (radar_model V6.17.0)

Causes: new outputs only -- junction temperature of every search waveform (junction_c), face heat (transmissions +
always-on electronics + pumps) against the derived cooling capacity (~15.9 MW per face, load 'heat' in the face
verdict), heat burst against the cold-plate buffer, ship heat (faces + conversion losses) against the 6 MW rejection
reserved for the radar. The junction check is off (measured: Tj <= 63 C even CW, user decision), so no waveform is
removed. 746 output values differ (new keys); no key figure, waveform set or confirmation mode changes.
N3 20.7 min: 197 passed; only the snapshot tests failed before the refreeze.

## 2026-10-25 -- step 4.3: scheduler (radar_model V6.18.0)

Causes: new outputs only -- report key "scheduler" (task loads per face, band and priority, mean waits, shedding,
synthetic timeline, common transmit slots and their eclipse, confirmation latency per sector against its
requirement); tracking outputs per face (p_share, false alarms per face, tracks per face, initiation time). No key
figure, waveform set or confirmation mode changes (103 values differ). Test missions: common S slots 0.1 to 4.3 % of
the time (eclipse 0.004 to 0.19 dB), every confirmation latency held (1.4 ms to 0.11 s at 95 %), no shedding, no
late track update. The always-on power and thermal-inertia entries are now read at import (the "every parameter is
read" test had found them unread when their functions were not called).
N3 19.6 min: 200 passed; the snapshot tests and test_every_parameter_is_read_by_the_code failed before the fix and
the refreeze.

## 2026-10-25 -- step 4.3 bis: scan order within a volume (radar_model V6.19.0)

Causes: new outputs only -- per sector and face, key "scan" in the scheduler report (real pointings of the hexagonal
lattice in (u, v), frame transmit time, uniformity of the coverage at 10 / 25 / 50 % of the frame, mean step, pointing
rate) and "revisit_spread_s" per face timeline; the search releases of the synthetic timeline now follow the real
pointings, so the start delays move by a few ms (189 values differ). No key figure, waveform set or confirmation mode
changes. Test missions: real pointings 0 to +20 % over the plan's area estimate (edge effects of small volumes);
uniformity at 25 % of the frame 0.92 to 1.0 on the large volumes, down to 0.36 on small or ragged ones.
Bench fix: the 'model' case stored the internal look-space object of ku_look (its repr holds a memory address, so the
snapshot only matched through the case cache); it is now dropped from the case output.
N3 21.6 min: 203 passed; only the snapshot tests failed before the refreeze.

## 2026-10-25 -- step 4.4: compute and data (radar_model V6.20.0)

Causes: new outputs -- report key "compute" (per face and band: operations per function, transported bits,
simultaneous RX beams, buffers, capacity, power of the processing and the corrected draw / heat, processing latency
per sector, cost of an in-flight reselection); Ku looks of the tracking budget carry their numbers (ku_confirm_wf,
wf_params); the confirmation latency now holds the computed processing latency instead of the provisional 1 ms
(scheduler.processing_s removed), so every latency_q95_s moves; two missions get new warnings: S partition waveforms
(4 sub-beams over 13.7 positions) need 155 to 171 simultaneous RX beams against the 64 of the beamformer
(mission_synthetic_mix F3-F4, mission_redundancy_demo F1, F3, F4). 92 values differ; no key figure, waveform set or
confirmation mode changes.
N3 20.7 min: 206 passed; only the snapshot tests and test_compute_budget_invariants (reads the snapshots) failed
before the refreeze.

## 2026-10-25 -- step 4.4: beamformer and memory capacities (radar_model V6.20.0, user decisions)

Causes: beamformer raised to 512 simultaneous RX beams in S and 32 in Ku (the beam warnings of mission_synthetic_mix
and mission_redundancy_demo disappear); new resources memory 4 TB and memory bandwidth 50 TB/s per face (output key
"memory" per face; traffic = writes of the received and compressed samples + one read per dwell, the banks working
on chip). 112 values differ, all under run/compute and the warnings; no compute alert left on the test missions.
N3 20.5 min: 207 passed; only the snapshot tests and test_compute_memory_counts (reads the snapshots) failed before
the refreeze.

## 2026-10-25 -- step 4.5: re-pointing in flight (radar_model V6.21.0)

Causes: band loss 'nav_pointing' (two-way beam shape of the navigation pointing error at 30 deg/s and 15 deg/s2:
3e-5 dB in S, 8e-4 dB in Ku) in every range, so every range, energy and time fraction moves slightly (ranges by at
most 0.04 %, one rounded bin range 324 -> 323 km); track pointing error + 4.4 arcsec per axis; new outputs: report
key "repointing" (navigation error per band, tenable acceleration, sector transit times between faces) and the
compute function "repointing" (~1e7 op/s per face). 3774 values differ; no waveform set, frequency, confirmation mode
or status changes.
N3 23.8 min: 207 passed; besides the snapshot tests, the model self-test run as a script (relative import of the new
module, fixed) and test_inertial_frame_with_identity_attitude_is_the_ship_frame (an ICRF volume now re-points in
flight whatever the attitude: the re-pointing work and its totals are allowed to differ, test adapted) failed; both
pass after the fixes.

## 2026-10-25 -- step 5.1: enriched mission model (radar_model V6.22.0)

Causes: new outputs -- per sector pd_cumulative, fa_per_rr and confirm_p_min; per face burn_through_energy and
burn_through_ku_time (0 unless the mission allows the burn-through); repointing loss_db_sized; the target terms of the
model case (presentation tables, spreads, policy). The class separability moves with the object-to-object and aspect
spreads now in the discrimination indices (systematic terms). 291 values differ; no waveform set, frequency,
confirmation mode, status or range changes (detection at the worst presentation is the frontal value of the present
tables; the RV is frontal).
N3 22.2 min: 211 passed; only the snapshot tests failed before the refreeze.

## 2026-10-26 -- step 5.2: global optimiser (radar_model V6.23.0)

Causes: new outputs -- power_allocation (the ship's 8 MW shared by the faces, by priority tier), global_opt (one pass
on every test mission: no coupling above its threshold, no better alternative for the mission), flight_table per
sector (up to 8 search plans spread over the band, degraded ones flagged); compute reselect_ops now counts the flight
table entries (e.g. 48 000 -> 96 000 op); per face alloc_MW and the energy load of the verdict = need / allocation
(the need uses the real processing power, about 10 kW instead of the 50 kW ceiling: loads about -0.02, e.g.
0.168 -> 0.147; the mission without operator cap gets the same load on every face, total need / 8 MW), p_left_kW and
the neighbour load of the re-pointing transit follow. Margin reuse is off by default (auto_alloc_max = 0): no output.
311 values differ; no waveform set, frequency, confirmation mode, range, face status or binding resource changes.
N3 23.0 min: 220 passed; only the snapshot tests and test_tracking_loads_add_up (reads the snapshots) failed before
the refreeze.

## 2026-10-26 -- step 5.2, pass P7: reallocation and saturation (radar_model V6.24.0)

Causes: new outputs -- per sector tracking alternatives[mode].faces (per-face loads of every confirmation mode, for
the Ku lever "confirmations to S2"); saturation on the missions with AT brackets (mission_synthetic_mix,
mission_target_library, mission_sky_demo: extra tracks of the manageable saturation per bracket alone and cumulative,
track floor t_max, entry of the critical saturation, first task shed); one new warning on mission_sky_demo (the
cumulative critical overflow cut back by bisection, F2 energy above 80 % at the linear estimate). realloc_mode NONE by
default: no margin reuse output; no load-ceiling alert on the test missions. 121 values differ, all additions; no
waveform set, frequency, confirmation mode, range, face status, load or binding resource changes.
N3 34.6 min (the saturation table adds assemblies on the missions with tracks): 232 passed; only the 9 snapshot tests
failed before the refreeze.

## 2026-10-27 -- step 5.3, passes P1 (verdict) and P2 (relaxation advice) (radar_model V6.26.0)

Causes: new output -- the key "verdict" on every mission (table of constraints with load, state OK / ALERT / NOK,
priority tier; limiting resource per face and for the mission; saturation state at the specification; relaxation
advice for the constraints in alert or failed). P1 was not refrozen (intermediate pass). 9 values differ (one per
mission, the added key); no other output changes; the model case does not change (model.json kept: the refreeze only
rewrote last-digit float noise on this laptop). Verdicts: mission_sky_demo NOK (EARTH: no admissible confirmation mode),
mission_environment NOK (E_EARTH: 1.3 % of the positions short of range, tolerance 1 %), mission_veille500 ALERT
(VEILLE_KV: 0.3 % short), the six others OK. tool.optimizer.track_margin_warn removed and tool.validation added: cost
table regenerated (fingerprint only, entries equal to 3e-15).
N3 34.8 min: 238 passed; only the 9 snapshot tests failed before the refreeze.

## 2026-10-27 -- step 5.3, pass P3 (redundancies and overlaps), step closed (radar_model V6.27.0)

Causes: new outputs -- "redundancy" (does the plan of sector A hold the need of sector B, with the retained plans),
"face_overlap" per sector (cost of the zone seen from the neighbouring face), "verdict.redundancy" and "verdict.overlap".
P3 was not refrozen (intermediate pass); pass P4 (threat sensitivity) was removed by the user, so this refreeze closes
step 5.3. 66 values differ, all additions (6 to 13 per mission); no value removed; the model case does not change.
Every other number differs only by last-digit float noise between the laptop (previous refreeze) and the desktop
(relative difference at most 5.7e-11, below the 1e-9 tolerance); rewritten by this refreeze. Cost table regenerated
(fingerprint only). N3 34.3 min on the desktop: 241 passed; only the 9 snapshot tests failed before the refreeze.

## 2026-10-28 -- step 5.4 (Monte-Carlo M1-M3), returns on 3.2, 3.3 and 5.2, prudent sizing RCS (radar_model V6.34.0)

Causes, accumulated since the last refreeze (V6.27.0; the intermediate passes V6.28 to V6.33 were not refrozen):
confirmation attempts and confirm_p_min 0.9995 from the track chain requirement (V6.32); accuracies at the
fluctuating SNR (kappa), Kalman steady state with misses, correlated misses, the eclipse as a whole echo loss (V6.33);
sizing RCS = class mean - 2 sigma of the class spread and the RV sized on its body only, kappa applied as energy x
kappa (V6.34; user decisions 1a, 2 and 4 after robustness test no. 1). 12232 values differ: shorter ranges against the
classes (model case: WF-LRS range RV -59.5 %, SHIP -29.2 %), more energy and Ku time per face; confirmation modes
KU1+7 -> S2 (mission_example S01, mission_example_csv S01, mission_redundancy_demo A5_SHORT, mission_sky_demo MOON);
no admissible confirmation mode left for A3_HIBAND, B5_LONG (mission_redundancy_demo), E_EARTH and E_RV_SPJ
(mission_environment: the RV body at -2 sigma holds no Ku look against its jammer). Verdicts: mission_veille500 ALERT
-> NOK, mission_redundancy_demo and mission_target_library OK -> NOK; mission_environment and mission_sky_demo stay
NOK; the four others OK. The test missions are not representative (user): accepted.
Three tests that the last N3 had not run since V6.32 / V6.33 brought up to date (the code was right):
test_s2_gains_kept_per_touch_grid_are_exact (confirmation attempts K3), test_mc_batch_kalman_reaches_the_steady_covariance
(updates drawn at pd_update, the steady state counts the misses), test_environment_mission_outputs (objects tested on
E_JAMMED, E_RV_SPJ no longer confirms). Cost table regenerated. N3 119.9 min on the laptop (on battery, with a sleep):
267 passed; the 10 snapshot tests and the 3 tests above failed before the refreeze.

## 2026-10-30 / 2026-11-08 -- rotation about the centre of gravity, band loss nav_lever (radar_model V6.36.0)

Cause: the ship turns about its centre of gravity (ship.model_cg_z_m, 59.3 m behind the apertures); the navigation is
taken to compensate the motion of the apertures in the phase and the error left costs the band loss 'nav_lever' (0.46 dB
at 14.5 GHz, 0.02 dB at 2.93 GHz, user decision). 8574 values differ: WF-LRS ranges -0.11 % (model case), slightly more
energy and Ku time per face. Waveform sets changed for T_SHIP (mission_target_library), E_EARTH (mission_environment,
range at worst scan -8.8 %), DEEP (-3.6 %) and ORBIT (mission_frames). No verdict changes. The change was coded and
committed on 30 Oct 2026 without its refreeze (done on another machine, left out of the repository); refrozen on
8 Nov 2026 on d36eeae, same 8574 values. Tests fixed, the code was right: test_aspect_rcs_direction_and_structure (the
apertures are 59 m from the ship's point), test_sim_view_offscreen (the view up is not always normal to the line of
sight), test_lunar_interception_scenario_loads (e = 5e-16 after the P73 equatorial axes),
test_every_parameter_is_read_by_the_code (gui.sim_view and gui.maneuver_node imported, sim.new_body_orbit_radii read:
the test depended on the order of the parallel tests). Nereid GM 1.7 km3/s2 (estimate, user). N3 86.2 min on the
desktop (suite 37.6 min): 320 passed, 14 failed before the refreeze (the 10 snapshot tests and the 4 above); the 18
tests passed afterwards.

## 2026-11-10 -- final allocation rule in the exact computation (pass R3), model V6.37.0

The ship's resources are shared by the final allocation rule (core/allocation.solve, allocate_rule) in place of the
pro-rata sharing (allocate(), removed): range first down to rho_min 0.8 then the revisit, search shares in the overlaps
of the scan cones moved to the neighbouring face at plan kept (face_overlap costs), load ceiling hard; degraded volumes
re-planned at rho x R until the plan fits (secant on the cost law, confirm_replans 4); a face's energy row = its need
over its own limit (feeder or operator cap) instead of need / pro-rata share; verdict state DEGRADED and the 'at the
limit' list; the always-on of the fast estimate at the processing's static share. 3606 values differ:
- mission_example, veille500, synthetic_mix, environment: no key figure changed (face energy rows, allocation keys);
- mission_example_csv: face energy rows -72 to -76 % (operator cap 2 MW: need of the face / 2 MW instead of the ship's
  load / pro-rata share);
- mission_redundancy_demo: +-0.02 %; mission_sky_demo, mission_frames: energy and S time moved between faces (moves in
  the overlaps, F1 / F2 +-5 to 11 %, S time +-17 to 57 %), totals nearly unchanged;
- mission_target_library (deliberately ~3x overloaded, F1 energy 299 %): its five volumes re-planned at rho_min x R
  (F1 228 %), the revisits giving way (T_RV 72.6 s for 20 s asked, T_SHIP 2788 s for 120 s); confirmation not
  converged after 4 re-plannings (said by an alert); waveform sets changed for T_RV, T_RV_RETRO, T_SHIP, T_DEBRIS,
  T_DECOY (shorter or longer dwells at the reduced range); verdict NOK as before (14 NOK).
Bug found by this N3 and fixed before the refreeze: a re-planned volume's range was composed twice (0.8 x 0.8 = 0.64,
below rho_min); range and revisit are now derived from one level on the request. N3 94.1 min on the desktop (suite
41.8 min): 337 passed, 11 failed before the refreeze (9 snapshot tests, test_tracking_loads_add_up,
test_verdict_on_the_frozen_missions); cases recomputed after the fix (61 min), 12 tests passed after the refreeze.

## 2026-11-12 -- listening time, relief of the needs already met, model V6.38.0

Three changes refrozen together (3452 values differ):
- realloc_mode default PRIO_SEARCH (committed on 2026-11-11, c020a38, not refrozen then): margin_reuse and saturation
  keys in every mission, the verdict's saturation mode NONE -> PRIO_SEARCH;
- compute budget (V6.38.0): a search look listens until the echo of its volume's range is back (a single pulse was
  counted 1 ms, ~150 km): S ops, bits, buffers and memory traffic per face up (mission_example: S ops x38 per face,
  3.7e12 -> 1.4e14 op/s, load 1e-6 -> 3.5e-5 of the modelled capacity); no energy or transmit time changed;
- relief ([tool.redundancy] relief): a volume's directions whose need a volume of the same or higher priority meets,
  with what it is served, leave its search budget (its targets keep their Ku confirmation and tracks over its whole
  volume; a volume relieved in full is RELIEVED, OK in the verdict); the covering volume listens to the relieved one's
  range on its share of positions in their common volume:
  - mission_redundancy_demo: B5_LONG RELIEVED (100 % by A5_SHORT; its confirmation still NOK, as before), B1_TRIM
    relieved 50 % by A1_TRIM (range at worst scan 2016 -> 2119 km), F3 S time +3.3 %; verdict NOK 2 as before;
  - mission_frames: HORIZON relieved 21 % by ORBIT: F1 S time -13.4 %, F1 Ku time +10.5 %, F2 Ku +4.9 % (its targets
    confirmed and tracked over its whole volume), waveform set of HORIZON changed (COHE 600 / 1000 us); verdict OK.
- Tests adapted: test_live_allocation_from_the_fast_estimate (realloc_mode NONE: with PRIO_SEARCH the need read at
  the shortened revisit was ~30 x the need), test_inertial_frame_with_identity_attitude_is_the_ship_frame (the
  reallocation's nominal compute share carries the re-pointing work too), the relief switch read at import.
Bugs found by this N3 and fixed before the refreeze: a volume relieved in full had no face (max() of nothing in
_assemble_once) and was NOK 'plan' with its confirmation and tracks left out (now RELIEVED); the Ku clutter's Doppler
residual (a tuple) multiplied as is (any exact run with a surface in reach and a coherent Ku look crashed; TEST_MOON_BASIC).
N3 111.6 min (suite 40.1 min): 338 passed, 13 failed before the refreeze; cases recomputed after the fixes (one code
edit during the impact report invalidated the cache: ~45 min lost); the 15 snapshot / verdict / touched tests passed
after the refreeze (4 s). core/cost_table.json regenerated by the N3.

## 2026-11-12 -- Ku confirmation clusters of 61 and 91 beams, model V6.39.0

Model change (radar_model V6.39.0, see its header): [tool.confirmation] ku_cluster_rings = [2, 3, 4, 5]: the
sequential confirmation clusters of 4 and 5 rings (61, 91 beams) offered beside 7, 19 and 37 (user's choice among
larger clusters / more margin / an S confirmation, after a diagnostic on TEST_MOON_BASIC: S01 at 15000 km failed by 5.9e-4
for 5e-4 with 37 beams, angle-limited by the weak early first detection). The optimiser keeps the cheapest cluster
that meets confirm_p_min.
- mission_redundancy_demo: A3_HIBAND and B5_LONG had no admissible confirmation mode: now KU1+7 (sequential x61 /
  x91); verdict NOK -> OK; F1 Ku time +58 %, F1 energy +2.45 %;
- mission_sky_demo: MOON confirmation S2 -> KU1+7 (sequential x61, cheaper): F2 S time -58 %, F2 Ku time x4, energy
  +0.01 %; verdict NOK as before (other rows);
- mission_example, mission_example_csv, mission_veille500, mission_synthetic_mix, mission_frames: no key figure
  changed; the reallocation pass (margin_reuse, at the real revisits) now finds a confirmation mode where it found
  none (mission_example: S01 and S03 "no admissible confirmation mode at the real revisits" gone, S03 then relieved
  2 % by S02; mission_frames: HORIZON / ORBIT range at the real revisit 2195 -> 2383 km / 2193 -> 2371 km);
- model, mission_target_library, mission_environment: unchanged.
- Test adapted: test_ku_cluster_superposition_loss_is_interpolated (the cluster sizes read from ku_cluster_rings).
N3 155.4 min (suite 86 min, was 40: the exact runs try the two larger clusters; one final test with 8 workers takes
most of it, to be looked at): 343 passed, 8 failed (7 snapshots + the adapted test) before the refreeze; the adapted
test passed after it (8 s).

## 2026-11-12 -- volume frames two_dir and track removed, velocity added (model V6.40.0 / V6.41.0)

- V6.40.0: frame "velocity" (X = the ship velocity, Z = orbit normal): used by no test mission.
- V6.41.0: frames two_dir and track removed (fixed in the sky as inertial). mission_frames: the volume AXIS (a 10 deg
  cap on the two_dir primary direction) is now the equivalent inertial cap (RA 344.542, Dec 50.554, radius 10 deg).
  Recomputed alone (11.7 min, the application running beside it): only the frame name of AXIS changed in the outputs
  (run/sectors/4/frame, run/repointing/sectors/AXIS/frame); no value. Refrozen for that case only; the other 10 cases
  are recomputed by the next N3 (core/ changed: case cache invalidated), their inputs unchanged.

## 2026-11-13 -- relief, just need, fast estimate, revisit required per direction (models V6.42.0 to V6.46.0)

Refrozen from the N3 of 13 November 2026 (V6.46.0, 46.0 min, shortened protocol: cases 2 at once, suite beside them):
model unchanged; 9 cases, 5191 values. Causes (no change was refrozen since V6.37.0, 10 November):
- V6.44.0 just need: the true targets of new_targets_per_rr / objects_per_rr and the tracks of n_targets are the PEAK,
  not a load: Ku time -52 / -56 % (mission_synthetic_mix F1 / F2), -47 / -63 % (mission_target_library F3 / F4),
  -8 to -10 % (mission_frames), -2.6 % (mission_veille500); energy within 2 %; peak budgets added (out["peak"]);
- V6.42.0 / V6.43.0 relief judged over all pairs at the asked revisit: mission_redundancy_demo F1 / F4 S time -20 %;
- V6.46.0 revisit required in every direction: mission_example S01 (5000 km, 20 s) is no longer relieved by S03
  (8000 km, 120 s; it was RELIEVED in the N3 of 12 November with V6.44-V6.45); S03 still relieved 2 % by S02;
- mission_target_library T_SHIP: 4 -> 3 waveforms; revisits and ranges within 1 %;
- V6.45.0 changes the fast estimate and the recalibration only (exact run unchanged: TEST_MOON_VELOCITY_FRAME identical).
Tests: 342 passed after the fixes (test_a_slower_revisit_never_meets_the_need new, its import fixed and run alone;
test_environment_mission_outputs, test_inertial_frame_..., test_turning_the_ship_... adapted to the just need and to the
shortened N3, run alone: 4 passed).

## 2026-11-13 (later) -- memory bandwidth 200 TB/s, redundancies on the cut volume (model V6.47.0)

Refrozen from the N3 of 13 November 2026 (V6.47.0, 59.1 min, shortened protocol): 341 / 342 tests passed before the
refreeze (test_compute_memory_counts read the 50 TB/s of the old snapshots: passes after it); 9 mission cases differ,
model unchanged (last-digit float noise only, below the tolerance). Causes, as foreseen by the impact list written before
the run:
- compute.memory_bw_tbps 50 -> 200 TB/s: memory.bandwidth_TB_per_s and the memory-bandwidth loads x0.25 everywhere (no
  state change; only effect in mission_veille500, mission_synthetic_mix, mission_sky_demo);
- the PRIO_SEARCH margin reuse the bandwidth bound goes to the next resource: mission_example S01 2.63 -> 1.0 s and S02
  1.19 -> 1.0 s (rr_min_s), S03 28.5 -> 3.6 s (F1 S beams); mission_example_csv S01 1.96 -> 1.0 s; mission_environment
  E_EARTH 65.6 -> 26.3 s, E_JAMMED 32.8 -> 13.1 s (F1 energy), F1 limiting resource memory bandwidth -> processing power;
  verdict states unchanged (OK, OK, NOK);
- redundancy.in_plan limited to the cut volume (relief on): verdict / run.redundancy now holds the relieved volumes
  (mission_example S03, mission_frames HORIZON, mission_redundancy_demo B1_TRIM and B5_LONG), empty before;
- NOT foreseen: mission_target_library drifts by 1e-9 to 9e-6 relative (scheduler delays, T_SHIP energies and revisit)
  with no state change; none of the changes touches these paths; assumed float summation order with two cases computed
  at once (not checked; user: refreeze anyway, 13 November 2026).

## 2026-11-13 (evening) -- appearing target, limb watch (model V6.49.0)

N3 of 13 November 2026 on the main PC (V6.49.0, 49.9 min, shortened protocol): 344 / 344 tests passed outside the
snapshots, 11 / 12 snapshot cases identical (none was expected to move: the other volumes keep the approach
criterion). Only mission_target_library differs: 27 values at 1e-8 to 1e-7 relative (scheduler delays of the search
volumes, T_SHIP rr_tenable_s, sector 2 energies), no state change, key figures equal to the displayed digits. Same
drift as at the V6.47.0 refreeze (float noise, cause not checked: cost table rebuilt on this PC or machine-dependent
rounding). Refrozen for this case only (user, 13 November 2026).

## 2026-11-14 -- verdict with the margin reuse (keys only), estimate memory (no output change)

N3 of 14 November 2026 (49.5 min): 351 / 351 tests passed outside the snapshots; 9 mission cases differ, model
identical. Every difference is a NEW key: the verdict's `with_reuse` (per constraint row: value, unit, load, state in
the state played at the real revisits of the margin reuse; per verdict: summary), 88 to 128 per case; 0 existing value
changed. The estimate's memory work of the same day (nested jobs in threads of one worker process, surface clutter by
blocks of directions, bit-identical) moves no output. Refrozen (user, 14 November 2026).

## 29 November 2026 -- step 5.7, models V6.50.1 to V6.53.2 (19-20 November 2026), REFROZEN

No N3 since the 14 November refreeze. Expected differences at the next N3 (to be checked, then refrozen on the user's
call):
- V6.50.1 (A4): reselect_ops output x10 in the 9 mission cases (reported only, out of load and verdict).
- V6.51.0 (B9, B11): search Pfa rounded down to 1/20 decade (search energies / times up, < 0.02 dB SNR), pulse_scale
  at full precision (scan times at 1e-3).
- V6.52.0 / V6.53.0 (B8 passes 1 and 2): RV hop decorrelation and common power part; missions with an RV change
  (confirmation and initiation dearer, e.g. RV KU1+7 0 dB 1 attempt 0.898 -> 0.852).
- V6.53.1 (E6): thermal.ship_heat_rejection_mw 6 -> 8 MW: ship heat_rejection_MW and heat_load outputs in every case,
  no verdict change (all cases below 2.6 MW).
- V6.53.2 (E7): jamming.null_min_offset_hpbw 1.0 -> 1.3: jammers between 1.0 and 1.3 HPBW no longer nulled; only
  mission_environment can change.
- Block E status changes (D -> V, 87 entries with no value change): no output change (cache stamps hash values only).

N3 of 29 November 2026 (desktop, 69.8 min, model V6.53.2, F1 coded): FAILURES, NOT refrozen.
- Test suite (no snapshots): 354 passed, 3 failed: (1) test_false_alarms_count_independent_cells (10.5 > 10 + 0.05):
  EXPECTED, reads the frozen pre-B9 outputs, passes after the refreeze; (2) test_verdict_on_the_frozen_missions: TEST
  DEFECT since the 14 Nov refreeze (verdict recomputed without `real`, so without `with_reuse`, against frozen rows
  that have it; computed runs keep 87-127 with_reuse rows as before): drop with_reuse from the comparison; (3)
  test_every_parameter_is_read_by_the_code: TEST DEFECT since 5.5 B (gui/timeline_window.py, which reads
  tool.display.timeline_view_s, is imported lazily): import it in the test.
- Snapshots: 10/10 cases differ, 17658 values (tests/.impact_last.md, local). NO verdict state and NO constraint
  state changed in any mission (OK: example, example_csv, frames, redundancy_demo, synthetic_mix; NOK: environment,
  sky_demo, target_library, veille500).
- TO EXPLAIN BEFORE THE REFREEZE: mission_example search frequencies changed: S01 2.77 -> 2.695 GHz (Pfa unchanged
  2.24e-9: cause unknown), S02 2.695 -> 2.77 (Pfa 1.41e-7 -> 1.26e-7, B9), S03 2.77 -> 2.845 (Pfa 2.24e-10 -> 2.00e-10,
  B9); S01 range at worst scan 6198 -> 6105 km (-1.5 %), T_sys S +/-0.36 %.
  EXPLAINED (29 November 2026, scripts in the scratchpad, old code e5ebc74 vs V6.53.2): it is B9 too. In a quiet
  spectrum the frequency is picked among 3 centres (2.695 / 2.77 / 2.845 GHz) at the default spacing 1.4 HPBW, then
  only the winner gets the spacing sweep. S01's exact Pfa differs per centre (cells per position): rounded down to
  1/20 decade it stays 2.24e-9 at 2.695 GHz but drops to 2.00e-9 at 2.77 and 2.845 GHz, which costs +0.6 % there
  (max(e, t) at 1.4 HPBW: 2.695 0.0024838 both codes; 2.77 0.0024744 -> 0.0024895; 2.845 0.0024760 -> 0.0024911).
  The near tie (< 0.4 % before B9) flips to 2.695 GHz, whose spacing sweep keeps 2.0 HPBW (plan 0.001895 -> 0.001903,
  +0.4 %). "Pfa unchanged" compared the chosen centres (2.77 before, 2.695 after), both on the 2.24e-9 grid point.
- Durations far above the references: suite 36.9 min (~12.5), mission_target_library ~26 min (~1.0, RV dearer since
  B8), mission_redundancy_demo ~20 min (~8.3).
- cost_table.json rebuilt by this N3 (model changed), committed with it.
Second N3 of 29 November 2026 (main PC, 63.0 min, after the two test defects fixed: with_reuse left out of the frozen
verdict comparison, gui.timeline_window imported): test suite 356 passed, 1 failed (the expected false-alarm test);
snapshots 17656 values differ (17658 on the desktop: 2 values of float noise between the machines), no verdict state
and no constraint state changed in any of the 9 missions (checked row by row). The S01 frequency change explained
(above). REFROZEN from the computed cases (update_snapshots.py); then the snapshot tests, the false-alarm test and the
frozen-verdict test: 14 passed.

N3 of 7 December 2026 (main PC, 41.5 min, code 687d3d1): self-test, cost table and the 10 cases OK; test suite 401
passed, 1 failed, 1 skipped: test_every_parameter_is_read_by_the_code, TEST DEFECT (loop.plan and sim.oracle, 6.4-1,
read tool.loop.plan_identity_rtol and sim.oracle.beam_cone_hpbw at import, never imported by the test; and
sim.rcs_files was read only through other tests' order): imports and rcs_truth.class_files() added in the test.
Before it, test_progress.py::test_progress_events_of_the_exact_calculation (TEST DEFECT since task k: the
mission-level stages now have their own phases): the 'last phase = plan' check restricted to the sector phases.
Snapshots: 16 values differ in 3 cases (synthetic_mix 6, sky_demo 5, target_library 5), all the saturation table
(/run/saturation, verdict saturation brackets / first_shed / load_ceiling) and its warning(s): EXPECTED, saturation
table never computed by default (user, 6 December 2026, 8c50ef9: "snapshots to refreeze in the next N3"); no other
value changed. REFROZEN from the computed cases (update_snapshots.py); snapshot tests 12 passed, the fixed tests passed.

## 9 December 2026 -- 6.4-DI, tracking domain of interest (model V6.54.0), REFROZEN

N3 of 9 December 2026 (main PC, 48.7 min): self-test, cost table and the 10 cases OK; test suite 441 passed, 1
failed, 1 skipped: test_verdict_on_the_frozen_missions (EXPECTED: the missions are migrated at loading, the frozen
outputs had the former brackets). Before it, the phase-1 tests: test_default_sectors_and_brackets_are_valid (TEST
DEFECT: a former bracket added to a volume carrying n_targets_peak; the two formats now checked apart);
cost_table.json rebuilt (radar_system.toml changed: [threat], di_radius_km; content identical within 3e-15).
Snapshots: 1347 values differ in 9 cases. Six cases: 18 each, the new keys track_file / track_file_energy /
track_file_ku_time at 0 or None only. Three cases with brackets migrated to the peak of tracks (sum of n_targets,
one derived bracket from the shortest range of interest to the range): synthetic_mix 661 (KV 0-250 + 250-500 km ->
50-500 km, tracking Ku time -0.1 to -0.6 % per face, energy unchanged, OK -> OK), target_library 395 (T_DECOY
200-600 -> 100-1000 km, shed at the peak 1.048 -> 1.081, ALERT -> ALERT, mission NOK -> NOK), sky_demo 183 (MOON
5-1000 -> 300-3000 km, NOK -> NOK). No constraint state changed in any mission (checked row by row). REFROZEN from
the computed cases (update_snapshots.py) with the user's OK.

## 11 December 2026 -- model V6.55.2 + rule planner (P1-P6) + gaps A / E, REFROZEN

N3 of 11 December 2026 (main PC, 53.3 min, code 6ad342d): self-test and 15 tests of test_physics.py FAILED, TEST /
PATH DEFECT of the core/ sub-packages (d64af0a), fixed in 184bce4 (self-test and the 15 tests pass again); the rest
of the suite 453 passed, 1 skipped. cost_table.json rebuilt (the broken staleness check; content identical within
2.7e-15), committed with this entry. Snapshots: 1688 values differ in 3 cases, from the model commits made after the
last refreeze (e25338c): V6.55.2 false alarms of a relieved volume, the rule planner P1-P6 (P4: rules by default),
gaps A and E (real queue).
- mission_redundancy_demo 1388: F1 energy +11.5 %, F1 S time +41.9 %, F4 energy +3.9 %, F4 S time +39.5 %, ranges at
  worst scan -0.05 %; face 0's real binding 'S beams' -> 'energy'; Ku confirmation max delay None <-> 0.0.
- mission_example 298: F2 energy +13.9 %, F2 Ku time +180 % (Ku beams_mean 0.023 -> 0.365, CFAR ops x18); Ku
  confirmation max delay of S03 None -> 0.0 on faces 1-3.
- mission_veille500 2: CONE_D2 limited_by 'F2 energy' -> 'ship energy' (margin reuse and verdict).
No verdict state and no constraint state changed (checked key by key). REFROZEN from the computed cases
(update_snapshots.py, the 3 cases) with the user's OK. The archived reference (V6.55.1) not refrozen.

## 12 December 2026 -- power from the ship, 2050 transmit set (model V6.57.0), heat in the play, REFROZEN

N3 of 12 December 2026 (main PC, 136.9 min: the cases and the suite side by side, the last N3 of that kind; code
025ffb2 + the fixes of this commit): self-test OK; the 10 cases computed; test suite 460 passed, 10 failed, 1 skipped:
test_verdict_on_the_frozen_missions and test_instant_profile_prices_the_tracks_by_the_step_3_3_model (EXPECTED, the
frozen outputs), the TEST_MOON_RV_ATTACK documents (mission plans of TEST_MOON_RV_ATTACK computed with the former model, to compute again),
test_confirm x3 (PRE-EXISTING: they fail on 0163e1b too), two subprocess timeouts (300 s, processor shared by the
phases), test_resume_with_a_volume_relieved_in_full (the pair no longer relieved: test adapted). Snapshots: 25760
values differ in the 10 cases, from V6.57.0 (S TRM 1 kW / Ku 50 W peak, PAE 0.75 / 0.58, duty ceiling 0.45, face
maximum 8.48 MW, radar 33.9 MW, cooling resized) and the face cap flag (allocation: capped = an operator cap below
the face's maximum).
- model: WF-LRS range -16.1 % (peak power / 2: x 0.5^(1/4)).
- The volumes keep their range by longer waveforms (mission_example S02 50 -> 100 us, S03 100 -> 200 us and a
  1500 us x 2 set): S time per face about x 2.0-2.1, energy +27 to +35 %; the heat load now reported per face.
- Volume states: mission_redundancy_demo B5_LONG RELIEVED -> OK (A5_SHORT's waveforms no longer cover it cheaply;
  A5_SHORT confirmation S2 -> KU1+7). Positions short of range (volumes at the performance limit): veille500
  VEILLE_KV 1.3 -> 9.7 %, synthetic_mix KV 0.0 -> 0.5 %, sky_demo EARTH 0.5 -> 3.2 %, environment E_EARTH 18.5 ->
  32.4 % and E_RV_SPJ 0.0 -> 8.8 %; every other volume unchanged in state.
REFROZEN from the computed cases (update_snapshots.py, the 10 cases) with the user's OK.

## 12 December 2026 (late evening) -- back to the optimistic transmit values (model V6.57.1), REFROZEN

- User: every value of the 2050 set (V6.57.0) back to its V6.56.1 value (S 2 kW / Ku 75 W peak, PAE 0.80 / 0.65,
  duty 0.65, supply 1 700 / 80 W, buffer 25 / 1.2 J, cooling 200 L/s, rejection 35 MW); kept: the face maximum derived
  (19.35 MW, pool 77.4 MW), the heat followed in the play, the face cap flag fix.
- N3 91.3 min (phases one after the other; test_saturation_table_only_when_asked stopped by the user's decision,
  not verified in this pass): 24 491 output values differ, the mirror of the 78e0264 refreeze: WF-LRS ranges
  +18.9 %, S time about -51 %, energy about -25 %, shorter S pulses (mission_example S01 20/50 -> 10/20 us, S03 the
  1.5 ms x2 train gone); B5_LONG back to RELIEVED (as before V6.57.0).
- Other failures of the pass, expected: the three test_confirm defects (fixed in the SK-F work), the TEST_MOON_RV_ATTACK
  documents (mission plans to compute again), test_environment_per_waveform_outputs (detail lost to a pytest-xdist
  internal error when the worker was stopped; to run again alone).

## 13 December 2026 (night) -- alignment bias 0.5 mrad, plots at the measured direction, REFROZEN

- User: the alignment bias of the confirmation and the tracking 1.1 -> 0.5 mrad per axis (tile quality and
  calibrations on targets of opportunity); each detection carries the direction the radar measured (`dir_meas`);
  ST out of the CMS's classes (`cms.class_excluded`, cost table rebuilt for its fingerprint).
- N3 179.4 min: 12 703 output values differ in the 10 cases; key figures within -0.5 % / +1.7 % (Ku time of the
  confirmations and track brackets, energy within 0.3 %); no volume changes state.
- Suite failures of the pass: two transient (cost table built before cms.class_excluded; MemoryError of
  test_saturation_table_only_when_asked under load, to run again alone), seven tests out of date and brought up to
  date (L10, TWS tracks, hidden bodies, measured directions in the player and the journal, look ids), the two
  TEST_MOON_RV_ATTACK document tests waiting for the mission plans (the parameter file changed).
REFROZEN from the computed cases (update_snapshots.py, the 10 cases) on the user's instruction ("Lancer, et
refiger").

## 14 December 2026 (evening) -- repointing acceleration 7.9 deg/s2 (c99e242), REFROZEN

- Cause of the differences: `repointing.accel_max_dps2` 15 -> 7.9 deg/s2 (c99e242, 13 December 2026), not refrozen
  since; it enters the navigation pointing and lever losses of every band, squared: Ku look energy about -3.7 % (track
  init -5.1 %, KV track energy fraction of mission_synthetic_mix 1.6391e-5 -> 1.5581e-5), S ranges +0.06 %; the
  verdict recomputed by test_verdict_on_the_frozen_missions differed from the frozen one on the Ku repointing rows;
  no mission changes state (mission_example OK -> OK).
- N3 of 14 Dec (bbf2bc3, 138 min): all 10 cases differ (ranges +0.06 %, Ku time up to -3.65 %, impact report
  `tests/.impact_last.md`); test_verdict_on_the_frozen_missions and
  test_instant_profile_prices_the_tracks_by_the_step_3_3_model failed on these frozen values only (the N3's exact
  case gives the test's value bit for bit).
- Code changed since that N3, none of it read by the snapshot cases: RV rename (41bccf5), documentation paths
  (c5024ff), the hot update of the play (radar/loop: plan t_s None, revisit phase [D] #41 scaled), truth/ pn and
  attitude targets toward launched RVs.
REFROZEN from the computed cases (update_snapshots.py, the 10 cases one by one) on the user's instruction ("refige
tout, puis cp").

## 15 December 2026 -- processing resized V6.58.0 and compute limits V6.59.0, REFROZEN

- Cause of the differences: V6.58.0 (600f922, 14 December 2026: power.dbf_kw 50 -> 400 kW, compute.memory_bw_tbps
  200 -> 2000 TB/s, compute.memory_tb 4 -> 8 TB, compute.beams_max_S 512 -> 1536, thermal.backend_loop_flow_l_s
  31 -> 40 L/s, face power derived) and V6.59.0 (f08f880: compute limits in the waveform choice), not refrozen since.
- What moved: the faces' limiting resource is now the heat (was the processing power: +350 kW always-on per face);
  storage spread 0.32 -> 0.31 s at peak power; some with_reuse constraint states change (mission_example and
  mission_redundancy_demo: a few OK -> NOK, ALERT -> OK; mission_sky_demo ALERT -> OK); mission_target_library: power
  allocation DEGRADED / SHORT -> OK, confirmation converged; model: Ku look costs up to +25 % (60 deg, 800 km).
- Seen in the N3 of 15 Dec after RTT-2/3/4 (test_compute_memory_counts, test_compute_budget_invariants,
  test_verdict_on_the_frozen_missions, test_instant_profile_prices_the_tracks_by_the_step_3_3_model failed on these
  frozen values only; all four pass after the refreeze, run one by one).
REFROZEN from the computed cases (update_snapshots.py, the 10 cases one by one, 2 workers) on the user's instruction
("regèle les snapshots puis N3 avec 2 workers").
