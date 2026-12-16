# Parameter traceability

This document is **generated** by `tools/gen_param_trace.py` at the end of every full test pass N3; do not edit it by hand. For every parameter of the model and of the scenario simulator it gives the value, unit, status, date and source written in `radar_system.toml`, the modules and functions of the code that read it (recorded while the N3 computes the test missions and runs the test suite), the section of the reference `Documentation/reference/design/radar_design.tex` that describes it, and the history of its changes of value and of status taken from git. The settings of the tool (`[tool.*]`) are listed in an annex with their value and unit only.

- Model version: **V6.60.0**
- Stamp of the values: `53522b5fb85f1db5`
- Stamp of the statuses: `70b56a633db70a87`
- Generated on 2026-12-16, at commit `c67f19e`
- Entries: 626 of the model and the simulator (V: 537, D: 89, ?: 0), 471 settings of the tool
- Readers recorded in: case_mission_environment, case_mission_example, case_mission_example_csv, case_mission_frames, case_mission_redundancy_demo, case_mission_sky_demo, case_mission_synthetic_mix, case_mission_target_library, case_mission_veille500, case_model, cost_table, self_test, suite
- Parameters read only when a module is loaded (a module constant): 204. For those, the reader given is the module, not the function in which the value acts.
- Parameters with no reader recorded: 7 (cms.ort_level, cms.ort_window_s, cms.ort_range_km, cms.ort_block_side, cms.ort_class, sim.record_chunk_s, sim.rv_launch.prep_delay_s)

The column "Read by" writes `module`: function, and "(module load)" marks a read when the module is loaded. The column "Reference" names the section of the reference that describes the parameter.

## Contents

- [`[meta]`](#meta) (1)
- [`[geometry]`](#geometry) (2)
- [`[aperture]`](#aperture) (11)
- [`[search_grid]`](#search_grid) (6)
- [`[detection]`](#detection) (6)
- [`[processing]`](#processing) (7)
- [`[power]`](#power) (11)
- [`[migration]`](#migration) (3)
- [`[multibeam]`](#multibeam) (4)
- [`[coherence]`](#coherence) (7)
- [`[estimation]`](#estimation) (3)
- [`[waveform]`](#waveform) (9)
- [`[thermal]`](#thermal) (18)
- [`[scheduler]`](#scheduler) (4)
- [`[repointing]`](#repointing) (8)
- [`[compute]`](#compute) (25)
- [`[band.S]`](#bands) (28)
- [`[band.S.losses_db]`](#bandslosses_db) (2)
- [`[band.S.errors]`](#bandserrors) (8)
- [`[band.S.rx]`](#bandsrx) (22)
- [`[band.S.tx]`](#bandstx) (5)
- [`[band.Ku]`](#bandku) (28)
- [`[band.Ku.losses_db]`](#bandkulosses_db) (2)
- [`[band.Ku.errors]`](#bandkuerrors) (8)
- [`[band.Ku.rx]`](#bandkurx) (22)
- [`[band.Ku.tx]`](#bandkutx) (3)
- [`[sky]`](#sky) (9)
- [`[sky.tb_k]`](#skytb_k) (7)
- [`[sky.surface]`](#skysurface) (4)
- [`[jamming]`](#jamming) (3)
- [`[jammers.SOJ_SHIP]`](#jammerssoj_ship) (3)
- [`[jammers.SOJ_ESCORT]`](#jammerssoj_escort) (3)
- [`[jammers.SPJ_SHIP]`](#jammersspj_ship) (3)
- [`[jammers.SPJ_POD]`](#jammersspj_pod) (3)
- [`[jammers.SPJ_RV]`](#jammersspj_rv) (3)
- [`[isolation]`](#isolation) (7)
- [`[targets.ST]`](#targetsst) (14)
- [`[targets.GENERIC]`](#targetsgeneric) (14)
- [`[targets.RV]`](#targetsrv) (23)
- [`[targets.SHIP]`](#targetsship) (14)
- [`[targets.DEBRIS]`](#targetsdebris) (14)
- [`[targets.DECOY]`](#targetsdecoy) (14)
- [`[confirmation]`](#confirmation) (4)
- [`[tracking]`](#tracking) (26)
- [`[threat]`](#threat) (29)
- [`[threat.level_L0]`](#threatlevel_l0) (5)
- [`[threat.level_L9]`](#threatlevel_l9) (5)
- [`[threat.level_L10]`](#threatlevel_l10) (1)
- [`[threat.class_weight]`](#threatclass_weight) (6)
- [`[threat.identity_weight]`](#threatidentity_weight) (6)
- [`[cms]`](#cms) (18)
- [`[ownship]`](#ownship) (2)
- [`[ship]`](#ship) (10)
- [`[ship.material_regions]`](#shipmaterial_regions) (1)
- [`[ship.materials.hull]`](#shipmaterialshull) (2)
- [`[ship.materials.radiator]`](#shipmaterialsradiator) (2)
- [`[sim]`](#sim) (22)
- [`[sim.rv_launch]`](#simrv_launch) (30)
- [`[sim.stream]`](#simstream) (7)
- [`[sim.oracle]`](#simoracle) (1)
- [`[sim.rv_pointing]`](#simrv_pointing) (6)
- [`[sim.rcs_files]`](#simrcs_files) (1)
- [`[sim.bodies]`](#simbodies) (2)
- [`[sim.planets]`](#simplanets) (8)
- [`[sim.moons]`](#simmoons) (41)
- [Annex: settings of the tool](#annex-settings-of-the-tool)

## `[meta]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `file_version` | "1.0" |  | V | 2026-11-20 | — | — | step 0.1: constants moved out of the code unchanged (model V6.0.12); locked at 5.7 block E (user, 2026-11-20) |

Changes of value and of status:

- 2026-11-20 (`497de02`) `file_version`: status D → V

## `[geometry]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `face_phi_deg` | [0.0, 90.0, 180.0, 270.0] | deg | V | 2026-10-20 | `radar/plan/optimizer.py`: (module load)<br>`radar/rf/environment.py`: face_phis<br>`radar/rf/environment.py`: ship_fingerprint<br>`radar/rf/radar_model.py`: (module load) | The radar: faces and geometry | 4 faces x 90 deg about the ship axis (Z = nose); confirmed in review 0.3 |
| `tilt_deg` | 25 | deg | V | 2026-10-19 | `radar/rf/environment.py`: ship_fingerprint<br>`radar/rf/radar_model.py`: (module load) | The radar: faces and geometry | all four arrays tilted toward +Z (nose), lighthouse model; was 20 deg (V6.0.12); confirmed in review 0.3 |

No change of value or of status since the entries were added.

## `[aperture]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `ku_trm_pitch_m` | 0.0104 | m | V | 2026-10-20 | `radar/rf/radar_model.py`: (module load) | Antenna model | emissive face of a Ku TRM, 10.4 x 10.4 mm |
| `ku_trm_per_trsa_side` | 25 | - | V | 2026-10-20 | `radar/rf/radar_model.py`: (module load) | Antenna model | 25 x 25 Ku TRMs (625) per TRSA |
| `s_trm_per_trsa_side` | 5 | - | V | 2026-10-20 | `radar/rf/radar_model.py`: (module load) | Antenna model | 5 x 5 S TRMs per TRSA (52 mm pitch, ~lambda/2; only divisor of 25 near lambda/2); recalled design discussion |
| `trsa_rows` | [6, 8, 10, 12, 14, 16, 16, 16, 16, 16, 16, 14, 12, 10, 8, 6] | - | V | 2026-10-20 | `radar/rf/radar_model.py`: (module load) | Antenna model | TRSAs per grid row, approximate octagon, rows centred (196 TRSAs) |
| `trsa_gap_m` | 0.0005 | m | V | 2026-10-20 | `radar/rf/radar_model.py`: (module load) | Antenna model | clear mechanical gap between adjacent TRSAs, dead region; 2 mm -> 0.5 mm at step 1.2 (user): the 2 mm pitch break between TRSAs made gap lobes next to the grating lobe (Ku -16.6 dB) that broke the RX sidelobe options at large scan; 0.5 mm needs CTE-matched TRSA / backplane materials (thermal excursion ~0.08 mm vs ~0.6 mm Al on CFRP over 100 K, estimate) |
| `rx_sll_options_db` | [-25.0, -30.0, -35.0] | dB | V | 2026-10-20 | `radar/rf/radar_model.py`: (module load) | Antenna model | peak sidelobe level of the RX weighting offered to the operator PER WATCH VOLUME (mission key rx_sll_db, one setting for S and Ku; default in [tool.mission_defaults.sector]); step 1.1 |
| `rx_taper_nbar` | 5 | - | V | 2026-10-20 | `radar/rf/radar_model.py`: (module load) | Antenna model | circular Taylor law of the RX weighting, nbar; its design level is fitted numerically so that the real octagon reaches each option (step 1.1) |
| `rx_taper_edge` | "inscribed" |  | V | 2026-11-20 | `radar/rf/radar_model.py`: (module load) | Antenna model | radius where the Taylor law reaches its edge value: inscribed = D_env / 2 (corner elements keep the edge value; higher efficiency than circumscribed for the same achieved level, step 1.1 exploration) \| circumscribed; locked at 5.7 E1 (user, 2026-11-20): +0.12-0.16 dB RX gain vs circumscribed, far sidelobes 1.2-1.6 dB higher in S (already below -33 dB), 0.2-0.35 dB in Ku |
| `grating_lobe_g0` | 0.02 | - | V | 2026-10-20 | `radar/rf/radar_model.py`: (module load) | Antenna model | width (in u) of the rise of \|Gamma\| as the first grating lobe approaches the visible region, \|G_gl\| = exp(-g / g0); this term alone with the 0.5 mm gaps: 0.76 dB per pass at 2.9 GHz / 75 deg (g = 0.018; 1.8 dB with the WAIM term), 0.02 dB at 2.85 GHz / 75 deg, ~0 at 2.8 GHz; with the former 2 mm gaps 3.0 dB at 2.9 GHz / 75 deg (step 1.2) |
| `tx_polarisation` | "linear_ev" |  | V | 2026-11-20 | `radar/rf/radar_model.py`: (module load) | Antenna model | TX polarisation: linear along e_v (face axis in the plane of the ship axis), one PA per TRM (step 1.2). No budget effect with the dual-pol RX; reference of Faraday (2.5) and polarimetry (3.3). Option to evaluate at 3.3: e_u / e_v switching per dwell (single PA + switch, ~0.1-0.2 dB); locked at 5.7 E2 (user, 2026-11-20): reference polarisation, e_u / e_v switching kept as the F5 option |
| `eta_ohmic` | 1 | - | V | 2026-10-20 | `radar/rf/radar_model.py`: (module load) | Antenna model | radiating-element efficiency, no feed in the digital V6 (local TX / pre-LNA paths are in TX_chain and T_sys); was 0.96 = V5.6.0 low-loss feed (sec. 5.1.7); can carry extra losses later |

Changes of value and of status:

- 2026-10-20 (`c5c2400`) `eta_ohmic`: value 0.96 → 1
- 2026-10-20 (`32df57b`) `trsa_gap_m`: value 0.002 → 0.0005
- 2026-11-20 (`497de02`) `rx_taper_edge`: status D → V
- 2026-11-20 (`497de02`) `tx_polarisation`: status D → V

## `[search_grid]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `beam_spacing_hpbw` | 1.4 | HPBW | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Detection criterion; Search optimiser | hexagonal TX beam lattice of the search, in TX beamwidths: optimum of the step-2.3 criterion (Pd AVERAGED over the cell, real pattern): 1.4 at Pd 0.9 per look, 1.6 at 0.5, flat within 0.1 dB from 1.3 to 1.6; was 1.04 (worst-point optimum, V6.0.10). Corner of a cell -7.9 dB, so the lattice must be shifted every frame (grid_dithering). Per-sector tuning at 3.1 |
| `beam_spacing_options_hpbw` | [1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.0] | HPBW | V | 2026-10-23 | `radar/estimate/cost_estimate.py`: _live_allocation<br>`radar/rf/radar_model.py`: (module load) | Detection criterion; Search optimiser | spacings the search optimiser tries for every sector, at every centre frequency, the cheapest kept (step 3.1, P5 E7 a: exact search; range 1.3-2.0 on a 0.1 step, user: the cumulative criterion lowers the Pd asked of a look, so the optimum often reached 1.6, the top of the step-2.3 range); beam_spacing_hpbw stays the value of the functions without a sector (fast estimate, model checks) |
| `grid_dithering` | true |  | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Detection criterion; Search optimiser | the scheduler shifts the search lattice every frame (random or 3-4 offset sequence, step 2.3 option a): a radially closing target does not stay at the same place of its cell, so its position is drawn anew at each revisit (only 'true' is implemented; scheduler rule for 4.3) |
| `rx_beam_spacing_hpbw` | 0.5 | HPBW_RX | V | 2026-10-20 | `radar/rf/radar_model.py`: (module load) | Detection criterion; Search optimiser | lattice of the digital RX beams formed in each TX position, in RX beamwidths (step 1.1, option C): residual RX grid loss 1.672 x 0.5^2 = 0.42 dB, ~3.4 RX beams per TX position at -25 dB (count -> compute load, 4.4); optimiser may tune it at 3.1 / 5.2 |
| `enable_grid_loss` | true |  | V | 2026-10-20 | `radar/rf/radar_model.py`: (module load) | Detection criterion; Search optimiser | mean TX grid loss over the cell (V6.0.1); mean vs worst point revisited at 2.3 |
| `frame_interleaved` | true |  | V | 2026-11-20 | `radar/rf/radar_model.py`: (module load) | Detection criterion; Search optimiser | echo wait hidden by interleaving positions (digital RX); false = dwell + 2R/c; scheduler assumption, to check at 4.3; locked at 5.7 E3 (user, 2026-11-20): checked by the 4.3 chronology, eclipse cost reinjected (5.2), imperfect interleaving covered by load_ceiling |

Changes of value and of status:

- 2026-10-21 (`102ea6f`) `beam_spacing_hpbw`: value 1.04 → 1.4
- 2026-11-20 (`497de02`) `frame_interleaved`: status D → V

## `[detection]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `pd` | 0.9 | - | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Detection criterion | search: CUMULATIVE probability of detection reached at the sector's range_km over the looks of a target closing at v_close_max (spaced v x RR, phase averaged), each look's Pd averaged over the target position (step 2.3, A1); Ku confirmation / tracking looks: single-look Pd. Per-sector setting at 5.1 |
| `pfa` | 1e-08 | - | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Detection criterion | false-alarm probability per independent cell in the 'pfa_cell' mode, and of the Ku confirmation / tracking looks (step 2.3, C3 / C5); 1e-6 until 2026-10-19 |
| `fa_mode` | "fa_rate" |  | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Detection criterion | false-alarm policy of the search (step 2.3, C1): 'fa_rate' = a tolerated number of false alarms per sector and per revisit (sector key fa_per_rr), the Pfa per cell follows the cell count; 'pfa_cell' = pfa per cell fixed. Mission setting at 5.1, confirmation cost in the optimiser at 5.2 |
| `pfa_min` | 1e-14 | - | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Detection criterion | lower bound of the derived Pfa per cell (step 2.3, C4) |
| `pfa_max` | 0.0001 | - | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Detection criterion | upper bound of the derived Pfa per cell (step 2.3, C4) |
| `cum_pd_floor` | 0.001 | - | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Detection criterion | looks whose Pd stays below this no longer count in the cumulative probability (step 2.3, A4: no other cap) |

No change of value or of status since the entries were added.

## `[processing]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `range_grid_oversampling` | 4 | - | V | 2026-10-21 | `radar/plan/compute.py`: (module load)<br>`radar/rf/radar_model.py`: (module load) | Signal processing | detection grid in range, samples per c / 2B (digital interpolation of the ADC samples): mean straddle 0.05 dB at -25 dB (0.54 at 1.25, 0.22 at 2), step 2.2 C1, optimistic end |
| `doppler_zero_padding` | 4 | - | V | 2026-10-21 | `radar/plan/compute.py`: (module load)<br>`radar/rf/radar_model.py`: (module load) | Signal processing | zero padding of the Doppler transform of a coherent block: mean straddle 0.07 dB (1.12 at 1, 0.29 at 2), step 2.2 C2, optimistic end |
| `doppler_window` | "none" |  | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Signal processing | Doppler weighting: none (no clutter to reject in space; Doppler sidelobes of strong targets at 2.4 / 2.5), step 2.2 C3 |
| `doppler_window_options_db` | [-30.0, -40.0] | dB | V | 2026-10-23 | `radar/rf/radar_model.py`: (module load) | Signal processing | Taylor Doppler weightings (nbar as range_taylor_nbar) the optimiser may give a coherent S search look where a surface clutters the sector (step 3.1, P4 Q5): sidelobes of the Doppler filter at these levels instead of -13 dB, weighting loss and wider filter computed; the default stays doppler_window |
| `cfar_type` | "CA" |  | V | 2026-10-22 | `radar/rf/radar_model.py`: (module load) | Signal processing | CA = cell-averaging CFAR (homogeneous thermal noise in space), step 2.2 D1; option OS = ordered statistic, robust to neighbouring targets (step 2.4, D3); option GO = greatest-of the two half windows, holds the Pfa at clutter edges (step 2.5, G1) |
| `cfar_os_rank_frac` | 0.75 | - | V | 2026-10-22 | `radar/rf/radar_model.py`: (module load) | Signal processing | OS-CFAR rank k = this x the reference cells (step 2.4, D3), loss exact for Swerling 1 on one sample |
| `cfar_ref_cells` | 1024 | - | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Signal processing | CFAR reference cells: loss 0.04 dB (0.64 at 64, 0.16 at 256), exact for Swerling 1 on one sample at the model Pd / Pfa and applied to every look (slightly prudent), step 2.2 D2-D3, optimistic end |

No change of value or of status since the entries were added.

## `[power]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `trm_technology` | "GaN-on-diamond, microchannel cooling" |  | V | 2026-10-20 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget | V5.6.0: The TRM employs a GaN-on-diamond semiconductor architecture combined with microchannel cooling, enabling high power density and efficient heat removal suitable for sustained spaceborne operation under high peak and average load conditions |
| `pae_duty_ref` | 0.1 | - | V | 2026-11-20 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget | duty at which band.<b>.pae_sat is specified (usual pulsed datasheet condition); PAE = pae_sat x tau / (tau + pae_t_edge_s) x min(1, 1 - pae_duty_slope (d - pae_duty_ref)), d = tau / PRI of a train (d_ref for a single pulse); step 1.3, replaces the constant pae 0.75 shared by S and Ku; locked at 5.7 E4 (user, 2026-11-20): datasheet convention, effect <= 0.04 dB over 0.05-0.20 |
| `psu_eff` | 0.95 | - | V | 2026-10-20 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget | power supply efficiency (CHAIN_EFF factor) |
| `distribution_eff` | 0.995 | - | V | 2026-12-12 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget | distribution efficiency (CHAIN_EFF factor); reverted to 0.995 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 0.993 in git 025ffb2) |
| `adc_w` | 0.1 | W | V | 2026-12-12 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget | one ADC (250 Msps, 13 bits), two per TRM (polarisations), always on (step 4.1, B1; optimistic end, today 0.3-1 W); replaces overhead_frac 3 %; reverted to 0.1 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 0.2 in git 025ffb2) |
| `dbf_kw` | 400 | kW | D | 2026-12-14 | `radar/estimate/cost_estimate.py`: always_on_static_w<br>`radar/plan/compute.py`: (module load)<br>`radar/rf/radar_model.py`: (module load) | Transmit chain and power budget | CEILING of the digital beamforming and processing power per face; 50 -> 400 kW (user 14 Dec 2026: the processing may consume far more than 50 kW if needed; processing capacity 0.8 x 400 kW / e_op 0.01 pJ = 3.2e19 op/s): sized on the scenario 'new scenario.json' S01 (full sphere, 15000 km, revisit 30 s, 1000 m2), whose t=0 plan needs per face 1.45e19 op/s, 860 TB/s of memory traffic, 747 S RX beams and 3.6 TB of buffers; design margin x2 over that need for the confirmations, the tracking and a second volume (user 14 Dec 2026: the processing architecture is undersized, the range must be held); it stays fed by the face (the face maximum draw, its reference allocation and the radar pool follow it, derived). Before (2026-10-25): CEILING of the digital beamforming and processing power per face (step 4.4, C4; was the always-on consumption of step 4.1, B3): it sets the processing capacity (radar/plan/compute.py) and stays the always-on figure of the power and heat budgets that size the plan (conservative); the consumption computed by step 4.4 is reported beside them. Since step 5.2 the ship's power allocation counts the consumption computed by step 4.4 (static share + load), and the fast estimate its static share (compute.static_frac) until an exact run measures it (user, 10 Nov 2026) |
| `control_kw` | 2 | kW | V | 2026-10-25 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget | control and housekeeping per face (step 4.1, B4) |
| `pump_frac` | 0.01 | - | V | 2026-12-12 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget | cooling pumps: this fraction of the face's mean dissipated heat (step 4.1, B5; step 4.2); 2 % -> 1 %: 200 L/s at 2-3 bar, pump efficiency 0.6 = 67-100 kW for 8 MW (user 2026-12-12, cooling-limited radar with 150 MWe on the ship) |
| `face_store_mj` | 5 | MJ | V | 2026-10-25 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget | energy storage per face, shared by S and Ku (step 4.1, D1: supercapacitors ~30 Wh/kg in 2050, ~46 kg) |
| `face_store_max_mw` | 15 | MW | V | 2026-10-25 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget | largest discharge power of the face storage (step 4.1, D2: covers the S peak ~12 MW or the Ku peak ~14 MW) |
| `store_dod` | 0.8 | - | V | 2026-10-25 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget | usable depth of discharge of the face storage (step 4.1, D3) |

Changes of value and of status:

- 2026-11-20 (`497de02`) `pae_duty_ref`: status D → V
- 2026-12-12 (`025ffb2`) `adc_w`: value 0.1 → 0.2
- 2026-12-12 (`8b3492d`) `adc_w`: value 0.2 → 0.1
- 2026-12-12 (`025ffb2`) `distribution_eff`: value 0.995 → 0.993
- 2026-12-12 (`8b3492d`) `distribution_eff`: value 0.993 → 0.995
- 2026-12-12 (`0163e1b`) `pump_frac`: value 0.02 → 0.01
- 2026-12-14 (`600f922`) `dbf_kw`: value 50 → 400

## `[migration]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `mode` | "COMPENSATED" |  | V | 2026-10-20 | `radar/rf/radar_model.py`: (module load) | Signal processing | COMPENSATED (residual loss) \| UNCOMPENSATED; velocity-bank processing cost at 2.2 / 4.4 |
| `residual_db` | 0.1 | dB | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Signal processing | residual loss of the migration compensation algorithm (keystone / Radon type) when the target crosses more than 1.5 cells over the dwell (step 2.2, B5, optimistic end of 0.1-0.3 dB; was 1.0 dB lump). The velocity-bank loss is computed (bank_max_loss_db) |
| `bank_max_loss_db` | 1 | dB | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Signal processing | velocity-hypothesis bank: step chosen so that a target half a step off costs this much (intra-pulse law of 2.1 + walk over the dwell); the MEAN loss over the step goes to the budget, the hypotheses to the false-alarm count and the compute load (step 2.2, B2, 0.5-2 dB) |

Changes of value and of status:

- 2026-10-21 (`90573c9`) `residual_db`: value 1 → 0.1

## `[multibeam]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `superposition_beams` | [2, 4, 8] | - | V | 2026-10-23 | `radar/rf/radar_model.py`: (module load) | Waveforms: transmit multibeam | beams of the phase-only superposition (step 3.1, C) |
| `superposition_loss_db` | [0.4, 0.6, 0.8] | dB | V | 2026-10-23 | `radar/rf/radar_model.py`: (module load) | Waveforms: transmit multibeam | TX loss of the phase-only superposition at 2 / 4 / 8 beams (power lost to the intermodulation of the constant-envelope sum), step 3.1, C |
| `partition_beams` | [2, 4] | - | V | 2026-10-23 | `radar/rf/radar_model.py`: (module load) | Waveforms: transmit multibeam | aperture partition: 2 halves (cut 'h' or 'v', both evaluated, Q3) or 4 quadrants; grid of positions on the widened sub-aperture beam (Q2 b), step 3.1, C |
| `tdm_beams` | [2, 4, 8] | - | V | 2026-10-23 | `radar/rf/radar_model.py`: (module load) | Waveforms: transmit multibeam | time multiplex, no loss: B full-power pulses back to back per PRI; blind range c B tau / 2, buffer and duty with B tau (Q1, step 3.1, C); not in the optimiser's space (never better than one beam in the TX-time budget) |

No change of value or of status since the entries were added.

## `[coherence]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `enable` | true |  | V | 2026-11-20 | `radar/rf/radar_model.py`: (module load) | Signal processing | coherence loss of the coherent blocks (target + oscillator + platform), step 2.2; locked at 5.7 E5 (user, 2026-11-20): model switch, false only to compare |
| `t0_k` | 1 | - | V | 2026-10-22 | `radar/rf/radar_model.py`: (module load) | Signal processing | target coherence time T0 = t0_k x lambda / (2 L omega), L and omega of the target class (step 2.4, B1; replaces the provisional t0_s 0.25 s of step 2.2); eta = exp(-(T / T0)^p) per coherent block |
| `p` | 2 | - | V | 2026-10-22 | `radar/rf/radar_model.py`: (module load) | Signal processing | exponent of the target coherence law: Gaussian Doppler spectrum of a rotating target (step 2.4, B2) |
| `lo_ref_ghz` | 10 | GHz | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Signal processing | carrier of the LO phase-noise table below; scaled to the carrier by +20 log(f / ref) |
| `lo_offsets_hz` | [1.0, 10.0, 100.0, 1000.0, 10000.0, 100000.0, 1000000.0] | Hz | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Signal processing | offsets of the LO phase-noise table (log-log interpolation, flat beyond the ends) |
| `lo_ssb_dbc_hz` | [-100.0, -120.0, -140.0, -150.0, -160.0, -170.0, -175.0] | dBc/Hz | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Signal processing | LO single-sideband phase noise at lo_ref_ghz, optimistic end (photonic, optical frequency division); a realistic space LO today: -60 / -90 / -110 / -130 / -140 / -150 / -155 dBc/Hz (step 2.2, A1) |
| `platform_motion_rms_m` | 1e-05 | m | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Signal processing | residual platform / structure motion over a coherent block after compensation, rms (step 2.2, A5, optimistic end of 10-100 um): phase 4 pi delta / lambda |

Changes of value and of status:

- 2026-10-22 (`008d583`) `p`: status D → V
- 2026-11-20 (`497de02`) `enable`: status D → V

## `[estimation]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `angle_crlb_margin` | 1.13 | - | V | 2026-10-20 | `radar/rf/radar_model.py`: (module load) | Antenna model (angle accuracy) | angle accuracy = Cramer-Rao bound of the full digital aperture (ML, sigma_u = lambda / (2 pi x_rms sqrt(2 SNR)), x_rms from the build-up) x this margin, same margin as k_f / k_r; replaces k_theta 0.5 x HPBW (step 1.1, option a): independent of the RX weighting |
| `k_f` | 0.6 | - | V | 2026-10-20 | `radar/rf/radar_model.py`: (module load) | Antenna model (angle accuracy) | Doppler estimator constant = single-tone CRLB 0.551 x 1.13 (same margin as the angle: angle_crlb_margin); was 0.5 (V5.4.0), below the bound |
| `range_crlb_kr` | 0.6 | - | V | 2026-10-20 | `radar/rf/radar_model.py`: (module load) | Antenna model (angle accuracy) | range estimator constant = CRLB of a rectangular spectrum (total bandwidth) 0.551 x 1.13 (same margin as the angle); was 1.3 (V5.4.0, no source); Taylor weighting derived from the real modulation at 2.1 |

Changes of value and of status:

- 2026-10-20 (`c5c2400`) `k_f`: value 0.5 → 0.6
- 2026-10-20 (`c5c2400`) `range_crlb_kr`: value 1.3 → 0.6

## `[waveform]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `modulations` | ["lfm", "nlfm"] |  | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Waveforms | modulation families modelled (step 2.1, A1): LFM (Doppler tolerant) and NLFM (low range sidelobes by the frequency law, no weighting loss); phase codes left out (Doppler intolerant at 25 km/s) |
| `nlfm_doppler_max_frac` | 0.02 | - | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Waveforms | NLFM used while f_d,max / B stays below this (A3, optimistic end of 1-5 %): at 25 km/s only above ~23 MHz in S, ~117 MHz in Ku; LFM beyond |
| `nlfm_mismatch_loss_db` | 0.1 | dB | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Waveforms | NLFM mismatch loss (A6, optimistic end of 0.1-0.3 dB); same main-lobe broadening and RMS bandwidth as the weighted LFM of the same sidelobe level |
| `range_psl` | "volume" |  | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Waveforms | range sidelobe level of the compressed pulse: 'volume' = the volume's RX sidelobe option rx_sll_db (A4: one sidelobe policy per volume, angle and range), or a level in dB (negative number) |
| `range_taylor_nbar` | 5 | - | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Waveforms | Taylor weighting of the LFM, receive only (A5, same law as the aperture): -25 / -30 / -35 dB -> loss 0.41 / 0.68 / 0.93 dB, broadening x1.18 / 1.27 / 1.34 (computed, radar_model.range_weighting) |
| `pa_am_pm_deg_per_db` | 2 | deg/dB | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Waveforms | PA AM/PM conversion, residual after correction (B5, B6; optimistic end of 2-10 deg/dB): phase drift as the buffer empties during the pulse, output only (quasi linear = a small Doppler offset) |
| `stagger_n_pri` | 3 | - | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Waveforms | range-ambiguous trains are staggered over this many PRIs (C5): resolves the range ambiguity and moves the blind zones; mean eclipsing loss -10 log(1 - (tau + recovery) / PRI) (C4) |
| `stagger_spread` | 0.1 | - | V | 2026-10-21 | `radar/rf/radar_model.py`: (module load) | Waveforms | PRI spread of the stagger, +/- this fraction around the nominal PRI (C5, 5-20 %); the dwell uses the nominal (mean) PRI |
| `pulse_tb_min` | 1 | - | V | 2026-10-23 | `radar/rf/radar_model.py`: (module load) | Waveforms | shortest pulse = this / B (time-bandwidth product 1, an unmodulated pulse: physical limit, Q5 a): floor of the 'no excess energy' shortening of a search pulse (step 3.1, C; PAs saturated, PAE of the shortened pulse exact, losses of the full pulse kept, Q4); at the floor the excess energy is kept |

No change of value or of status since the entries were added.

## `[thermal]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `coolant_cp_kj_kgk` | 2.5 | kJ/(kg K) | V | 2026-12-12 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget: thermal budget | coolant heat capacity (SmartCoolant derivative, 2050-2060: +10 % over 2020); reverted to 2.5 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 2.4 in git 025ffb2) |
| `coolant_h_w_m2k` | 3000 | W/(m2 K) | V | 2026-12-12 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget: thermal budget | heat transfer coefficient in the micro-channels (2050-2060: +50 % over the 2020 pumped value 2050); reverted to 3000.0 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 2800.0 in git 025ffb2) |
| `coolant_density_kg_l` | 0.8 | kg/L | V | 2026-10-25 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget: thermal budget | coolant density |
| `microchannel_area_factor` | 10 | - | V | 2026-12-12 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget: thermal budget | wetted area of the micro-channels over the footprint; reverted to 10.0 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 9.0 in git 025ffb2) |
| `plate_fluid_dt_max_k` | 30 | K | V | 2026-12-12 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget: thermal budget | largest plate-to-fluid temperature difference (plate <= 85 C at the 55 C outlet): admissible flux 90 W/cm2, 11.9 MW per face; was 40 K with a 20 C fluid (user 2026-12-12, cooling-limited radar with 150 MWe on the ship) |
| `coolant_rise_k` | 20 | K | V | 2026-12-12 | `radar/rf/radar_model.py`: (module load)<br>`radar/rf/radar_model.py`: frontend_temp_k | Transmit chain and power budget: thermal budget | coolant temperature rise across a face, loops at 35 -> 55 C (was 10 K; user 2026-12-12, cooling-limited radar with 150 MWe on the ship) |
| `coolant_inlet_c` | 35 | C | V | 2026-12-12 | `radar/rf/radar_model.py`: (module load)<br>`radar/rf/radar_model.py`: frontend_temp_k | Transmit chain and power budget: thermal budget | coolant temperature at the inlet of the cold plate (B4); 35 C so that the ship rejects above it (was 20 C; user 2026-12-12, cooling-limited radar with 150 MWe on the ship) |
| `fluid_volume_l` | 2500 | L | V | 2026-12-12 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget: thermal budget | coolant volume of a face loop (C3, thermal inertia): plate 26 L + manifolds 150 L + two 15 m risers at 29 cm 2000 L + exchanger 300 L; was 50 L, not consistent with the flow (user 2026-12-12, cooling-limited radar with 150 MWe on the ship); reverted to 2500.0 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 1250.0 in git 025ffb2) |
| `face_loop_flow_l_s` | 200 | L/s | V | 2026-12-12 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget: thermal budget | flow of a face loop (V6.56.0): caps its capacity at flow x cp x rise = 8.0 MW (worst face heat 7.45 MW); 29 cm pipes at 3 m/s (user 2026-12-12, cooling-limited radar with 150 MWe on the ship); reverted to 200.0 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 95.0 in git 025ffb2) |
| `backend_loop_flow_l_s` | 40 | L/s | D | 2026-12-14 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget: thermal budget | user 2026-12-14: 31 -> 40 L/s (capacity about 1.6 MW, load about 0.93 at the face maximum draw) after power.dbf_kw 50 -> 400 kW (the loop carried about 1.48 MW, load 1.2); 3.5 m/s in the 12 cm pipes. Before: flow of the backend loop of a face (V6.56.0): PSU and distribution losses + beamforming / control, capacity 1.24 MW; 12 cm pipes (user 2026-12-12, cooling-limited radar with 150 MWe on the ship); reverted to 31.0 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 17.0 in git 025ffb2) |
| `lna_fluid_dt_k` | 5 | K | V | 2026-12-12 | `radar/rf/radar_model.py`: frontend_temp_k | Transmit chain and power budget: thermal budget | receive front end above the face loop mean fluid temperature (V6.56.0): front end at 35 + 20 / 2 + 5 = 50 C, fixed per configuration (user 2026-12-12, cooling-limited radar with 150 MWe on the ship) |
| `structure_heat_capacity_kj_k` | 90 | kJ/K | V | 2026-10-25 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget: thermal budget | cold plate and structure of a face, ~100 kg (C3) |
| `plate_rise_max_k` | 10 | K | V | 2026-10-25 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget: thermal budget | admissible rise of plate and fluid during a burst (C4): thermal buffer = inertia x this |
| `tj_max_c` | 225 | C | V | 2026-12-12 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget: thermal budget | largest GaN junction temperature (B5, optimistic end of 200-225 C); reverted to 225.0 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 215.0 in git 025ffb2) |
| `ship_heat_rejection_mw` | 35 | MW | V | 2026-12-12 | `radar/rf/radar_model.py`: (module load) | Transmit chain and power budget: thermal budget | ship heat rejection reserved for the radar, shared by the faces (D1); 6 -> 8 MW 5.7 E6 (2026-11-20); 8 -> 35 MW (user 2026-12-12, cooling-limited radar with 150 MWe on the ship), to confirm with the ship life-support / engineering designer; ~30000 m2 of two-sided radiator at 55 C; requirement on the ship; reverted to 35.0 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 15.0 in git 025ffb2) |
| `shed_p5_frac` | 0.8 | - | V | 2026-12-12 | `radar/loop/schedule.py`: (module load) | Transmit chain and power budget: thermal budget | play (V6.56.1): a face whose loop buffer (inertia x plate_rise_max_k) is filled above this sheds P5 (the margin reuse: its search back to the RR asked) (user 2026-12-12, phase 2 of the cooling: the heat followed in time during the play) |
| `shed_p4_frac` | 0.9 | - | V | 2026-12-12 | `radar/loop/schedule.py`: (module load) | Transmit chain and power budget: thermal budget | play (V6.56.1): above this the face sheds P4 too (its search volumes of tier P4 wait); P0-P3 never shed, an alert above 1 (user 2026-12-12, phase 2 of the cooling: the heat followed in time during the play) |
| `shed_resume_frac` | 0.7 | - | V | 2026-12-12 | `radar/loop/schedule.py`: (module load) | Transmit chain and power budget: thermal budget | play (V6.56.1): the shedding of a face stops when its buffer falls under this (hysteresis) (user 2026-12-12, phase 2 of the cooling: the heat followed in time during the play) |

Changes of value and of status:

- 2026-11-20 (`497de02`) `ship_heat_rejection_mw`: value 6 → 8
- 2026-12-12 (`025ffb2`) `backend_loop_flow_l_s`: value 31 → 17
- 2026-12-12 (`8b3492d`) `backend_loop_flow_l_s`: value 17 → 31
- 2026-12-12 (`025ffb2`) `coolant_cp_kj_kgk`: value 2.5 → 2.4
- 2026-12-12 (`8b3492d`) `coolant_cp_kj_kgk`: value 2.4 → 2.5
- 2026-12-12 (`025ffb2`) `coolant_h_w_m2k`: value 3000 → 2800
- 2026-12-12 (`8b3492d`) `coolant_h_w_m2k`: value 2800 → 3000
- 2026-12-12 (`0163e1b`) `coolant_inlet_c`: value 20 → 35
- 2026-12-12 (`0163e1b`) `coolant_rise_k`: value 10 → 20
- 2026-12-12 (`025ffb2`) `face_loop_flow_l_s`: value 200 → 95
- 2026-12-12 (`8b3492d`) `face_loop_flow_l_s`: value 95 → 200
- 2026-12-12 (`0163e1b`) `fluid_volume_l`: value 50 → 2500
- 2026-12-12 (`025ffb2`) `fluid_volume_l`: value 2500 → 1250
- 2026-12-12 (`8b3492d`) `fluid_volume_l`: value 1250 → 2500
- 2026-12-12 (`025ffb2`) `microchannel_area_factor`: value 10 → 9
- 2026-12-12 (`8b3492d`) `microchannel_area_factor`: value 9 → 10
- 2026-12-12 (`0163e1b`) `plate_fluid_dt_max_k`: value 40 → 30
- 2026-12-12 (`0163e1b`) `ship_heat_rejection_mw`: value 8 → 35
- 2026-12-12 (`025ffb2`) `ship_heat_rejection_mw`: value 35 → 15
- 2026-12-12 (`8b3492d`) `ship_heat_rejection_mw`: value 15 → 35
- 2026-12-12 (`025ffb2`) `tj_max_c`: value 225 → 215
- 2026-12-12 (`8b3492d`) `tj_max_c`: value 215 → 225
- 2026-12-14 (`600f922`) `backend_loop_flow_l_s`: value 31 → 40

## `[scheduler]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `latency_frac` | 0.1 | - | V | 2026-10-25 | `radar/plan/scheduler.py`: (module load) | Scheduler | confirmation latency required when the sector gives no latency_max_s: this x the time to impact at the detection range (E3) |
| `update_jitter_frac` | 0.1 | - | V | 2026-10-25 | `radar/plan/scheduler.py`: (module load) | Scheduler | a track update starting later than this x its period counts as a miss (A4) |
| `calibration_max_delay_frac` | 0.1 | - | V | 2026-10-25 | `radar/plan/scheduler.py`: (module load) | Scheduler | a calibration may slip by at most this x its interval (A5) |
| `eclipse_flag_db` | 0.5 | dB | V | 2026-10-25 | `radar/plan/scheduler.py`: (module load) | Scheduler | eclipse of the echoes by the common transmit slots flagged above this (C2) |

No change of value or of status since the entries were added.

## `[repointing]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `rate_max_dps` | 30 | deg/s | V | 2026-10-25 | `radar/track/repoint.py`: (module load)<br>`truth/attitude.py`: (module load) | Re-pointing in flight | A1: largest angular rate of the ship (user, step 4.5) |
| `accel_max_dps2` | 7.9 | deg/s2 | V | 2026-12-13 | `radar/track/repoint.py`: (module load)<br>`truth/attitude.py`: (module load) | Re-pointing in flight | A2: largest angular acceleration of the ship, every axis (roll too); ship spec Pitch/Yaw Flip time 9.8 s: 180 deg at rate_max 30 deg/s gives 6 + 30/a = 9.8 s (user, 13 Dec 2026; was 15); unmeasured between two navigation messages |
| `nav_rate_hz` | 100 | Hz | V | 2026-10-25 | `radar/track/repoint.py`: (module load)<br>`truth/engine.py`: (module load) | Re-pointing in flight | A3: navigation messages per second |
| `nav_latency_s` | 0.005 | s | V | 2026-10-25 | `radar/track/repoint.py`: (module load)<br>`truth/engine.py`: (module load) | Re-pointing in flight | A4: delay of a navigation message |
| `attitude_sigma_arcsec` | 1 | arcsec | V | 2026-10-25 | `radar/track/repoint.py`: (module load)<br>`truth/engine.py`: (module load) | Re-pointing in flight | A5: attitude knowledge, 1 sigma per axis (star trackers 2050, optimistic end) |
| `rate_sigma_dps` | 0.0001 | deg/s | V | 2026-10-25 | `radar/track/repoint.py`: (module load)<br>`truth/engine.py`: (module load) | Re-pointing in flight | A6: angular rate knowledge, 1 sigma per axis |
| `tolerance_hpbw` | 0.05 | HPBW | V | 2026-10-25 | `radar/track/repoint.py`: (module load) | Re-pointing in flight | C2: rms navigation pointing error allowed, in beamwidths |
| `ops_per_pointing` | 100 | op | V | 2026-10-25 | `radar/track/repoint.py`: (module load) | Re-pointing in flight | E1: rotation, (u, v) and face choice of one pointing; also per raster direction for the mask of a volume not tied to the ship, once per frame |

Changes of value and of status:

- 2026-12-13 (`c99e242`) `accel_max_dps2`: value 15 → 7.9
- 2026-12-13 (`e1ab9fa`) `accel_max_dps2`: value 7.9 → 15
- 2026-12-13 (`4fe37f1`) `accel_max_dps2`: value 15 → 7.9

## `[compute]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `transport_S` | "raw" |  | V | 2026-10-25 | `radar/plan/compute.py`: (module load) | Compute and data | A1: S sends the TRSA channels to the face processor (50 channels per TRSA, fewer than the beams a dwell forms); 'raw' \| 'subarray_beams' |
| `transport_Ku` | "subarray_beams" |  | V | 2026-10-25 | `radar/plan/compute.py`: (module load) | Compute and data | A1: Ku forms partial beams in each TRSA (1250 channels for a few beams) and sends them; 'raw' \| 'subarray_beams' |
| `iq_bits` | 16 | bit | V | 2026-10-25 | `radar/plan/compute.py`: (module load) | Compute and data | A2: word length of I and of Q after the digital down-conversion in the TRSA (sample rate brought to adc_oversampling x the signal bandwidth) |
| `beams_max_S` | 1536 | - | D | 2026-12-14 | `radar/plan/compute.py`: (module load) | Compute and data | A3: simultaneous digital RX beams the face beamformer forms in S (a resource against the need); 512 -> 1536 (user 14 Dec 2026): sized on the scenario 'new scenario.json' S01 (full sphere, 15000 km, revisit 30 s, 1000 m2), whose t=0 plan needs per face 1.45e19 op/s, 860 TB/s of memory traffic, 747 S RX beams and 3.6 TB of buffers; design margin x2 over that need for the confirmations, the tracking and a second volume (user 14 Dec 2026: the processing architecture is undersized, the range must be held). Before (2026-10-25, 512): A3: simultaneous digital RX beams the face beamformer forms in S (a resource against the need); raised from 64 by the user after step 4.4 (S partition waveforms need up to 171): about 1e16 op/s, negligible against the capacity |
| `beams_max_Ku` | 32 | - | V | 2026-10-25 | `radar/plan/compute.py`: (module load) | Compute and data | A3: simultaneous digital RX beams the face beamformer forms in Ku; raised from 16 by the user after step 4.4 |
| `nulling_dof` | "trsa" |  | V | 2026-10-25 | `radar/plan/compute.py`: (module load) | Compute and data | A4: degrees of freedom of the adaptive jammer nulling: 'trsa' (the TRSA outputs of the face) \| 'element' (every channel) |
| `ops_per_cmac` | 8 | op | V | 2026-10-25 | `radar/plan/compute.py`: (module load) | Compute and data | B1: real operations per complex multiply-accumulate |
| `fft_ops_factor` | 10 | op | V | 2026-10-25 | `radar/plan/compute.py`: (module load) | Compute and data | B2: an FFT-based step costs this x N log2 N real operations (pulse compression by fast convolution, Doppler transform) |
| `cfar_ops_per_cell` | 10 | op | V | 2026-10-25 | `radar/plan/compute.py`: (module load) | Compute and data | B4: operations per tested cell and hypothesis (cell-averaging CFAR with a running sum) |
| `nulling_snapshots_per_dof` | 2 | - | V | 2026-10-25 | `radar/plan/compute.py`: (module load) | Compute and data | B5: training snapshots of the covariance estimate, per degree of freedom |
| `track_update_ops` | 10000 | op | V | 2026-10-25 | `radar/plan/compute.py`: (module load) | Compute and data | B6: operations per track update (Singer filter of step 3.3) |
| `e_op_pj` | 0.01 | pJ | V | 2026-10-25 | `radar/plan/compute.py`: (module load) | Compute and data | C1: energy per operation of the processing circuits, memory included (C3); today 0.5-1 pJ, 2050 range 0.01-0.1, optimistic end |
| `e_bit_pj` | 0.05 | pJ | V | 2026-10-25 | `radar/plan/compute.py`: (module load) | Compute and data | C2: energy per transported bit (TRSA -> face -> central); today 1-5 pJ, 2050 range 0.05-0.5, optimistic end |
| `static_frac` | 0.2 | - | V | 2026-10-25 | `radar/estimate/cost_estimate.py`: always_on_static_w<br>`radar/plan/compute.py`: (module load) | Compute and data | C4: share of the processing power ceiling (power.dbf_kw) always consumed (leakage, clocks); the rest follows the load |
| `link_trsa_tbps` | 4 | Tbit/s | V | 2026-10-25 | `radar/plan/compute.py`: (module load) | Compute and data | C5: capacity of one TRSA -> face link |
| `face_input_tbps` | 400 | Tbit/s | V | 2026-10-25 | `radar/plan/compute.py`: (module load) | Compute and data | C5: input capacity of the face processor |
| `memory_tb` | 8 | TB | D | 2026-12-14 | `radar/plan/compute.py`: (module load) | Compute and data | memory of the face processor for the coherent buffers; 4 -> 8 TB (user 14 Dec 2026): sized on the scenario 'new scenario.json' S01 (full sphere, 15000 km, revisit 30 s, 1000 m2), whose t=0 plan needs per face 1.45e19 op/s, 860 TB/s of memory traffic, 747 S RX beams and 3.6 TB of buffers; design margin x2 over that need for the confirmations, the tracking and a second volume (user 14 Dec 2026: the processing architecture is undersized, the range must be held). Before (2026-10-25, 4 TB): memory of the face processor for the coherent buffers (user, after step 4.4): optimistic end of 0.5-4 TB for 2050-2060 (a high-end module holds 0.2-0.3 TB today, density about x1.15 per year) |
| `memory_bw_tbps` | 2000 | TB/s | D | 2026-12-14 | `radar/plan/compute.py`: (module load) | Compute and data | memory bandwidth of the face processor; 200 -> 2000 TB/s (user 14 Dec 2026): sized on the scenario 'new scenario.json' S01 (full sphere, 15000 km, revisit 30 s, 1000 m2), whose t=0 plan needs per face 1.45e19 op/s, 860 TB/s of memory traffic, 747 S RX beams and 3.6 TB of buffers; design margin x2 over that need for the confirmations, the tracking and a second volume (user 14 Dec 2026: the processing architecture is undersized, the range must be held). Before (2026-11-13, 200 TB/s): memory bandwidth of the face processor (user, 13 Nov 2026: working value 200 TB/s, to refine later; was 50 TB/s after step 4.4, NOK 119-149 % on TEST_MOON_VELOCITY_FRAME): writes of the received and compressed samples + one read per dwell (the banks work on chip, user decision) |
| `flight_table_entries_max` | 8 | - | V | 2026-11-20 | `radar/plan/optimizer.py`: (module load) | Compute and data | step 5.2 P5: precomputed search plans kept per sector for the flight (one per S centre frequency, spread over the band, degraded ones included and flagged); proposed value kept by the user; locked at 5.7 block E (user, 2026-11-20) |
| `flight_table_bytes_per_entry` | 64 | B | V | 2026-11-20 | `radar/plan/compute.py`: (module load)<br>`radar/plan/optimizer.py`: (module load) | Compute and data | step 5.2 P5: memory of one (plan, scan-bin group) entry of a flight table: waveform parameters, frequency, lattice, range and face loads; proposed value kept by the user; locked at 5.7 block E (user, 2026-11-20) |
| `reselect_ops_per_entry` | 10000 | op | V | 2026-11-19 | `radar/plan/compute.py`: (module load) | Compute and data | E1: operations to re-evaluate one precomputed (waveform, scan bin) entry when the measured spectrum changes in flight: the measured spectrum (~1000 bins) weighted by the filter response of the candidate frequency, 8 op per complex MAC, ~8e3 op; step 5.7 point A4 (user): reported only, kept out of the compute load and the verdict (45 groups x 1e4 = 4.5e5 op per reselection, >= 7 orders of magnitude below the face load) |
| `load_max_frac` | 0.9 | - | D | 2026-12-14 | `radar/plan/compute.py`: (module load) | Compute and data | user 14 Dec 2026, step PROC-B (the processing / memory limits enter the waveform choice of the exact, LIGHT and real-time planners): a waveform is chosen only if the processing of each face stays at or below this fraction of its capacity ((power.dbf_kw x (1 - static_frac) - transport power) / e_op_pj), the volumes of a face sharing it in proportion to their positions on it; the 10 % left are kept for the confirmations, the tracking and the in-flight reselection |
| `memory_bw_max_frac` | 0.9 | - | D | 2026-12-14 | `radar/plan/compute.py`: (module load) | Compute and data | user 14 Dec 2026, step PROC-B (the processing / memory limits enter the waveform choice of the exact, LIGHT and real-time planners): the memory traffic of each face at or below this fraction of memory_bw_tbps, shared as load_max_frac; 10 % kept for the confirmations, the tracking and the in-flight reselection |
| `memory_max_frac` | 0.9 | - | D | 2026-12-14 | `radar/plan/compute.py`: (module load) | Compute and data | user 14 Dec 2026, step PROC-B (the processing / memory limits enter the waveform choice of the exact, LIGHT and real-time planners): the coherent buffers of each face at or below this fraction of memory_tb, shared as load_max_frac; 10 % kept for the confirmations, the tracking and the in-flight reselection |
| `rr_stretch_max` | 10 | - | D | 2026-12-14 | `radar/plan/compute.py`: (module load) | Compute and data | user 14 Dec 2026, step PROC-B (the processing / memory limits enter the waveform choice of the exact, LIGHT and real-time planners): when no waveform fits a volume's share of the compute, its range is held and its revisit stretched until the compute fits, at most this factor x the revisit asked (the volume DEGRADED, reason compute); beyond it the volume is NOK (compute) with the least costly waveform |

Changes of value and of status:

- 2026-10-25 (`7dd1577`) `beams_max_Ku`: value 16 → 32
- 2026-10-25 (`7dd1577`) `beams_max_S`: value 64 → 512
- 2026-11-13 (`44398b3`) `memory_bw_tbps`: value 50 → 200
- 2026-11-19 (`204575e`) `reselect_ops_per_entry`: value 1000 → 10000
- 2026-11-20 (`497de02`) `flight_table_bytes_per_entry`: status D → V
- 2026-11-20 (`497de02`) `flight_table_entries_max`: status D → V
- 2026-12-14 (`600f922`) `beams_max_S`: value 512 → 1536
- 2026-12-14 (`600f922`) `memory_bw_tbps`: value 200 → 2000
- 2026-12-14 (`600f922`) `memory_tb`: value 4 → 8

## `[band.S]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `usable_lo_ghz` | 2.6 | GHz | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | S band, widened at step 3.1 (W1, user): 2.70 -> 2.60 GHz; no grating-lobe limit downward (mismatch unchanged down to 2.55 GHz), limited by the TRM PA / LNA / element / WAIM bandwidth; locked at 5.7 block E (user, 2026-11-20) |
| `usable_hi_ghz` | 2.93 | GHz | V | 2026-11-20 | `radar/rf/radar_model.py`: _band<br>`radar/rf/radar_model.py`: _visible_r_lam_d | The radar: bands and roles; Band model | S band, widened at step 3.1 (W2, user): 2.90 -> 2.93 GHz; the 52.1 mm mean element pitch sets the wall: active mismatch at 70 deg 0.97 dB per pass at 2.93 GHz (= the 75 deg value already accepted at 2.7 GHz), 2.35 dB at 2.95 GHz, grating lobe visible at 3.0 GHz / 70 deg; locked at 5.7 block E (user, 2026-11-20) |
| `core_lo_ghz` | 2.66 | GHz | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | lower edge of the core band (no edge loss inside); raised-cosine derating from here down to usable_lo_ghz (step 1.4); widened at step 3.1 (W3): 220 MHz core = 2/3 of the 330 MHz usable band, as before (was 2.74); locked at 5.7 E8 (user, 2026-11-20) |
| `core_hi_ghz` | 2.88 | GHz | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | upper edge of the core band, raised cosine up to usable_hi_ghz (step 1.4); widened at step 3.1 (W3, was 2.86); locked at 5.7 E8 (user, 2026-11-20) |
| `edge_derating_db` | 1 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | TOTAL (round-trip) loss at the usable band edges: TRM PA / LNA / filters / WAIM detuned off the core band; raised cosine between core and usable edges, AVERAGED over the occupied spectrum [f - B/2, f + B/2] (step 1.4); 0.5 -> 1.0 dB at step 3.1 (W4): 12 % relative band instead of 7 %, harder for the PA and the WAIM; it also carries the PAE drop off the core band (pae_sat kept); locked at 5.7 E8 (user, 2026-11-20) |
| `scan_max_deg` | 75 | deg | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | scan limit up to scan_break_ghz; kept at step 1.4 |
| `scan_break_ghz` | 2.85 | GHz | V | 2026-10-20 | `radar/rf/radar_model.py`: _band<br>`radar/rf/radar_model.py`: _visible_r_lam_d | The radar: bands and roles; Band model | above this frequency the scan limit is scan_max_hi_deg |
| `scan_max_hi_deg` | 70 | deg | V | 2026-10-20 | `radar/rf/radar_model.py`: _band<br>`radar/rf/radar_model.py`: _visible_r_lam_d | The radar: bands and roles; Band model | scan limit above scan_break_ghz, KEPT at step 1.4 (user, option a): with the 0.5 mm gaps the mismatch at the band top and 75 deg is only 1.8 dB per pass, but the skirt of the grating lobe reaches the horizon there and the element pattern (which would attenuate it) is not modelled; revisit when it is |
| `waim_match_deg` | 45 | deg | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | scan angle where the WAIM matches the array (current-sheet model): mismatch per pass 0.13 dB at broadside, 0 at 45 deg, 0.56 at 70, 1.05 at 75 deg (step 1.2) |
| `p_pk_trm_w` | 2000 | W | V | 2026-12-12 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | peak power per TRM at the PA OUTPUT (reference plane 1, where the PAE is defined; review 0.3): the PA -> element path is the derived loss TX_chain, [band.<b>.tx] + the shared circulator; reverted to 2000.0 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 1000.0 in git 025ffb2) |
| `pae_sat` | 0.8 | - | V | 2026-12-12 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | (step 3.1, W7: kept over the widened 2.60-2.93 GHz band, MORE optimistic there; the edge loss carries the off-core drop) S-band PA saturated PAE at pae_duty_ref: today's high-power GaN ~55-65 % over the band, best lab results ~75-80 % (harmonic tuning); 0.80 = optimistic 2050-60 (was 0.75 shared with Ku); GaN-on-diamond TRMs with microchannel cooling (V5.6.0: high power density and efficient heat removal for sustained spaceborne operation under high peak and average load); values = credible but optimistic 2050-2060 assumptions chosen by the user at step 1.3; locked at 5.7 E9 (user, 2026-11-20); reverted to 0.8 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 0.75 in git 025ffb2) |
| `pae_t_edge_s` | 2e-07 | s | V | 2026-12-12 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | DC-on time without full RF per pulse (drain switching, gate-bias / phase settling): today 0.5-2 us; 0.2 us = fast integrated switches + local buffer (2050-60); -1 % PAE on a 20 us pulse; locked at 5.7 E9 (user, 2026-11-20); reverted to 0.2e-6 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 3e-07 in git 025ffb2) |
| `pae_duty_slope` | 0.05 | - | V | 2026-12-12 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | relative PAE loss per unit duty above pae_duty_ref (channel heating), GaN-on-diamond + microchannels: -2.75 % at d = 0.65; locked at 5.7 E9 (user, 2026-11-20); reverted to 0.05 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 0.07 in git 025ffb2) |
| `eta_illum_tx` | 1 | - | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | TX illumination efficiency |
| `allowed_roles` | ["SEARCH", "TWS", "CONFIRM"] |  | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | S = search / TWS, and CONFIRM for the S2 touch (the sector's search waveform pointed on a detection, step 3.2 D1): radar-software band-use policy, defined with the radar functions and scheduler (3.x / 4.3); TWS reserved for track-while-scan (3.3); locked at 5.7 E10 (user, 2026-11-20) |
| `pol_rx_dual` | true |  | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | dual-polarised digital RX (per-TRM ADC) |
| `pol_track_est_loss_db` | 0.05 | dB | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | dual-pol RX, TRACK looks: the target polarisation is known from the previous looks, coherent recombination with estimated weights, residual estimation loss (step 1.5). Detection looks (search, confirmation) recombine by the GLRT on the unknown polarisation: loss COMPUTED, SNR_req(n + 1) - SNR_req(n) (radar_model.pol_recombination_loss_db), no entry; it replaces the 0.5 dB placeholder pol_loss_dual_db. S has no TRACK role today (entry kept for symmetry) |
| `pol_loss_single_db` | 3 | dB | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | single-pol RX on a depolarising target; kept to study a single-pol receiver (used only if pol_rx_dual = false) |
| `trm_supply_w` | 1700 | W | V | 2026-12-12 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | continuous supply capacity of one TRM (step 4.1, C1, proposal of step 1.3): mean electrical power within a train and recharge of the buffer between pulses; a waveform beyond it is removed; reverted to 1700.0 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 600.0 in git 025ffb2) |
| `rth_fast_k_w` | 0.02 | K/W | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | junction-to-plate thermal resistance of a TRM PA, fast pole (die), Foster network (step 4.2, B1-B3) |
| `tau_fast_s` | 1e-05 | s | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | time constant of the fast pole |
| `rth_slow_k_w` | 0.03 | K/W | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | junction-to-plate thermal resistance, slow pole (diamond spreader) |
| `tau_slow_s` | 0.001 | s | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | time constant of the slow pole |
| `e_buf_trm_j` | 25 | J | V | 2026-12-12 | `radar/rf/radar_model.py`: (module load)<br>`radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | per-TRM energy buffer (local capacitor bank feeding the pulse); was 5 J (no source). tau_max = 0.2 x 25 x 0.8 / 2000 W = 2.0 ms, wanted by the user for very long range search (blind range ~300 km is a non-event at 10000 km; the dwell time is driven by the pulse count at the long PRI); 5 cm3 at 5 J/cm3 (2050); ~270 kg of S + Ku buffers per face at 1 J/g (open point); locked at 5.7 block E (user, 2026-11-20); reverted to 25.0 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 13.5 in git 025ffb2) |
| `buffer_max_fraction` | 0.2 | - | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | largest fraction of the buffer one pulse may draw: PA power follows the stored energy, so the pulse ends at 1 - 0.2 = -0.97 dB (mean loss 0.46 dB at the limit); was 0.5 (-3 dB end of pulse, too much for a coherent radar). Sets tau_max (step 1.3); locked at 5.7 E10 (user, 2026-11-20) |
| `bi_max_mhz` | 200 | MHz | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | instantaneous bandwidth ceiling = the whole usable S band, confirmed at step 1.4: with the digital true-time delay the limit is the per-TRM converters and filters (ADC rate / data: step 4.4) |
| `true_time_delay` | "digital_per_trm" |  | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | beam steering by digital true-time delay in every TRM: no beam squint, no aperture-fill limit (step 1.4). 'none' = phase steering: the signal bandwidth is then limited to c / (D_env sin theta) (~75 MHz at 75 deg) |
| `duty_max` | 0.65 | - | V | 2026-12-12 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | TRM duty ceiling on pulse trains (N > 1), hard limit in the waveform check: GaN-on-diamond + microchannels make channel heating non-limiting; 0.65 = user choice, used only when useful. ECLIPSING (receiver deaf 65 % of the time) is not modelled until 2.1: high-duty choices optimistic until then; locked at 5.7 block E (user, 2026-11-20); reverted to 0.65 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 0.45 in git 025ffb2) |

Changes of value and of status:

- 2026-10-20 (`e2ebb90`) `allowed_roles`: status V → D
- 2026-10-20 (`e2ebb90`) `bi_max_mhz`: value 0 → 200
- 2026-10-20 (`7099b38`) `bi_max_mhz`: status D → V
- 2026-10-20 (`c814182`) `buffer_max_fraction`: value 0.5 → 0.2
- 2026-10-20 (`c814182`) `duty_max`: value 0 → 0.65
- 2026-10-20 (`c814182`) `e_buf_trm_j`: value 5 → 25
- 2026-10-20 (`7099b38`) `edge_derating_db`: value 1.5 → 0.5
- 2026-10-20 (`e2ebb90`) `pol_loss_single_db`: status D → V
- 2026-10-22 (`b4be91e`) `core_hi_ghz`: value 2.86 → 2.88
- 2026-10-22 (`b4be91e`) `core_lo_ghz`: value 2.74 → 2.66
- 2026-10-22 (`b4be91e`) `edge_derating_db`: value 0.5 → 1
- 2026-10-22 (`b4be91e`) `usable_hi_ghz`: value 2.9 → 2.93
- 2026-10-22 (`b4be91e`) `usable_lo_ghz`: value 2.7 → 2.6
- 2026-10-24 (`8720343`) `allowed_roles`: value ["SEARCH", "TWS"] → ["SEARCH", "TWS", "CONFIRM"]
- 2026-11-20 (`497de02`) `allowed_roles`: status D → V
- 2026-11-20 (`497de02`) `buffer_max_fraction`: status D → V
- 2026-11-20 (`497de02`) `core_hi_ghz`: status D → V
- 2026-11-20 (`497de02`) `core_lo_ghz`: status D → V
- 2026-11-20 (`497de02`) `duty_max`: status D → V
- 2026-11-20 (`497de02`) `e_buf_trm_j`: status D → V
- 2026-11-20 (`497de02`) `edge_derating_db`: status D → V
- 2026-11-20 (`497de02`) `pae_duty_slope`: status D → V
- 2026-11-20 (`497de02`) `pae_sat`: status D → V
- 2026-11-20 (`497de02`) `pae_t_edge_s`: status D → V
- 2026-11-20 (`497de02`) `usable_hi_ghz`: status D → V
- 2026-11-20 (`497de02`) `usable_lo_ghz`: status D → V
- 2026-12-12 (`025ffb2`) `duty_max`: value 0.65 → 0.45
- 2026-12-12 (`8b3492d`) `duty_max`: value 0.45 → 0.65
- 2026-12-12 (`025ffb2`) `e_buf_trm_j`: value 25 → 13.5
- 2026-12-12 (`8b3492d`) `e_buf_trm_j`: value 13.5 → 25
- 2026-12-12 (`025ffb2`) `p_pk_trm_w`: value 2000 → 1000
- 2026-12-12 (`8b3492d`) `p_pk_trm_w`: value 1000 → 2000
- 2026-12-12 (`025ffb2`) `pae_duty_slope`: value 0.05 → 0.07
- 2026-12-12 (`8b3492d`) `pae_duty_slope`: value 0.07 → 0.05
- 2026-12-12 (`025ffb2`) `pae_sat`: value 0.8 → 0.75
- 2026-12-12 (`8b3492d`) `pae_sat`: value 0.75 → 0.8
- 2026-12-12 (`025ffb2`) `pae_t_edge_s`: value 2e-07 → 3e-07
- 2026-12-12 (`8b3492d`) `pae_t_edge_s`: value 3e-07 → 2e-07
- 2026-12-12 (`025ffb2`) `trm_supply_w`: value 1700 → 600
- 2026-12-12 (`8b3492d`) `trm_supply_w`: value 600 → 1700

## `[band.S.losses_db]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `finite_precision` | 0.3 | dB | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | Radar equation and loss budget | finite-precision processing, the part of the former DSP 2.0 dB that stays an entry (step 2.1, Q5); the weighting / mismatch part (~1.0 dB) is now computed per look (loss 'compression', [waveform]) |
| `Ku_blockage` | 0.2 | dB | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | Radar equation and loss budget | blockage of the S aperture by the Ku array |

No change of value or of status since the entries were added.

## `[band.S.errors]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `trm_phase_deg` | 1 | deg | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | Other functions: array errors and calibration | random residual phase error per TRM after calibration, 1 sigma (B1, optimistic end; today 2-3 deg) |
| `trm_amp_db` | 0.1 | dB | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | Other functions: array errors and calibration | random residual amplitude error per TRM, 1 sigma (B1, optimistic end; today 0.2-0.3 dB) |
| `trsa_phase_deg` | 0.5 | deg | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | Other functions: array errors and calibration | residual phase error correlated per TRSA (local reference, line lengths), 1 sigma (B2) |
| `trsa_amp_db` | 0.05 | dB | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | Other functions: array errors and calibration | residual amplitude error correlated per TRSA, 1 sigma (B2) |
| `drift_phase_deg_min` | 0.1 | deg/min | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | Other functions: array errors and calibration | thermal phase drift between calibrations, correlated per TRSA (A5; range 0.05-0.5) |
| `drift_amp_db_min` | 0.01 | dB/min | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | Other functions: array errors and calibration | thermal amplitude drift between calibrations, correlated per TRSA (A5) |
| `cal_interval_s` | 300 | s | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | Other functions: array errors and calibration | interval between two calibrations of a face (A2; 10 s to 10 min today, microchannel cooling limits the drift) |
| `cal_duration_s` | 0.01 | s | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | Other functions: array errors and calibration | duration of one calibration of a face (A3; energy neglected, A4); taken from the face's transmit time |

No change of value or of status since the entries were added.

## `[band.S.rx]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `rx_chain_w` | 0.5 | W | V | 2026-10-25 | `radar/rf/radar_model.py`: <genexpr><br>`radar/rf/radar_model.py`: _band | Receive chain | receive chain per polarisation channel (LNA, amplifiers, LO distribution), always on (step 4.1, B2) |
| `attenuator_max_db` | 30 | dB | V | 2026-10-25 | `radar/rf/radar_model.py`: (module load)<br>`radar/rf/radar_model.py`: _band | Receive chain | switchable attenuator per look AFTER the LNA (no noise-figure penalty while the echo is strong), for close tracking below the unsaturated range: that range / 10^(A/40) (step 3.3, E3) |
| `attenuator_step_db` | 10 | dB | V | 2026-10-25 | `radar/rf/radar_model.py`: (module load)<br>`radar/rf/radar_model.py`: _band | Receive chain | attenuator steps (step 3.3, E3) |
| `t_ant_k` | 3.2 | K | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | Receive chain | COLD-SKY antenna temperature in S: CMB 2.73 K + minimum galactic ~0.5 K at high latitude (step 1.5; was 10 K = CMB + a median galactic). The galactic plane and the bodies in front of the face are added by direction from the mission sky ([sky], radar/rf/sky.py) |
| `lna_nf_ref_k` | 320 | K | V | 2026-12-12 | `radar/rf/radar_model.py`: _band | Receive chain | physical temperature at which lna_nf_db holds (was t_phys_frontend_k, physical temperature of the front end, median of 290-350 K (TRM dissipation, see 4.2)); the front end now sits at the cooling loop temperature (radar_model.frontend_temp_k, 50 C) and the LNA noise temperature scales with it (user 2026-12-12, cooling-limited radar with 150 MWe on the ship) |
| `circulator_loss_db` | 0.3 | dB | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | Receive chain | circulator / T-R switch, median of 0.2-0.4 dB |
| `limiter_loss_db` | 0.35 | dB | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | Receive chain | LNA protection limiter (TX leakage of 2 kW), median of 0.2-0.5 dB |
| `pre_lna_line_db` | 0.2 | dB | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | Receive chain | filter and lines before the LNA, median of 0.1-0.3 dB |
| `lna_nf_db` | 0.75 | dB | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | Receive chain | LNA noise figure, median of 0.5-1.0 dB |
| `lna_gain_db` | 27.5 | dB | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | Receive chain | LNA gain, median of 25-30 dB |
| `post_lna_nf_db` | 8 | dB | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | Receive chain | analog chain after the LNA, median of 6-10 dB |
| `post_lna_gain_db` | 20 | dB | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | Receive chain | gain of the analog chain after the LNA, median of 15-25 dB |
| `digital_noise_db` | 0.05 | dB | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | Receive chain | digital processing noise (finite precision), below 0.1 dB |
| `adc_enob` | 13 | bit | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | Receive chain | effective number of bits of the per-TRM ADC (I/Q baseband, one per polarisation channel): today ~12.3 at 250 Msps; 13 = optimistic end of 11-13 for 2050-60 at low power per channel |
| `adc_fullscale_dbm` | 10 | dBm | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | Receive chain | ADC full-scale power (sine), optimistic end of 0..+10 dBm: sets the derived ADC noise figure and the clipping level |
| `adc_oversampling` | 1.25 | - | V | 2026-10-21 | `radar/plan/compute.py`: (module load)<br>`radar/rf/radar_model.py`: _band | Receive chain | complex sample rate / instantaneous bandwidth (anti-alias filter margin): fs = 1.25 x bi_max_mhz = 250 Msps |
| `clip_backoff_db` | 3 | dB | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | Receive chain | peak of signal + noise kept below full scale: clipping level = P_FS - 3 dB |
| `lna_p1db_in_dbm` | 10 | dBm | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | Receive chain | LNA input 1 dB compression, rugged GaN LNA (2050-60): blocking by leaks outside the channel (isolation matrix) |
| `post_lna_op1db_dbm` | 15 | dBm | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | Receive chain | output 1 dB compression of the analog chain after the LNA; load-time check: >= adc_fullscale_dbm + clip_backoff_db (the ADC clips first) |
| `limiter_recovery_s` | 5e-08 | s | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | Receive chain | limiter recovery after each pulse, optimistic end (today PIN limiters 0.1-1 us; self-protected GaN LNAs): receiver deaf for tau + recovery, output for the eclipsing model (step 2.1) |
| `preselect_rej_db` | 80 | dB | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | Receive chain | filter before the LNA: rejection of the other band (Ku at the S front end), optimistic end of 40-80 dB (isolation matrix) |
| `post_rej_db` | 80 | dB | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | Receive chain | down-conversion / anti-alias filtering before the ADC: rejection of the other band, optimistic end of 40-80 dB |

Changes of value and of status:

- 2026-10-21 (`4bcaa5d`) `t_ant_k`: value 10 → 3.2

## `[band.S.tx]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `harmonic_filter_db` | 0.15 | dB | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | Transmit chain and power budget | harmonic filter after the PA, median (S) |
| `harmonic_in_ku_dbc` | -45 | dBc | V | 2026-10-21 | `radar/rf/isolation.py`: (module load)<br>`radar/rf/radar_model.py`: _band | Transmit chain and power budget | level of the S PA harmonic that falls in the Ku band (5th today), saturated harmonic-tuned GaN, optimistic end of -25..-45 dBc (isolation matrix, step 1.5) |
| `harmonic_filter_rej_in_ku_db` | 80 | dB | V | 2026-10-21 | `radar/rf/isolation.py`: (module load)<br>`radar/rf/radar_model.py`: _band | Transmit chain and power budget | rejection of the S harmonic filter at that harmonic, optimistic end of 50-80 dB |
| `cal_coupler_db` | 0.05 | dB | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | Transmit chain and power budget | calibration coupler, median (S) |
| `line_to_element_db` | 0.1 | dB | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | Transmit chain and power budget | line and transition to the radiating element, median (S) |

No change of value or of status since the entries were added.

## `[band.Ku]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `usable_lo_ghz` | 13.5 | GHz | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | Ku band |
| `usable_hi_ghz` | 14.5 | GHz | V | 2026-10-20 | `radar/rf/radar_model.py`: _band<br>`radar/rf/radar_model.py`: _visible_r_lam_d | The radar: bands and roles; Band model | Ku band |
| `core_lo_ghz` | 13.7 | GHz | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | lower edge of the core band (no edge loss inside); raised-cosine derating from here down to usable_lo_ghz (step 1.4, optimistic 2050-60, relative band ~7 %); was the usable band minus 1/6 of its width, copied from the former Ku band; locked at 5.7 E11 (user, 2026-11-20) |
| `core_hi_ghz` | 14.3 | GHz | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | upper edge of the core band, raised cosine up to usable_hi_ghz (step 1.4); locked at 5.7 E11 (user, 2026-11-20) |
| `edge_derating_db` | 0.5 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | TOTAL (round-trip) loss at the usable band edges: TRM PA / LNA / filters / WAIM detuned off the core band; raised cosine between core and usable edges, AVERAGED over the occupied spectrum [f - B/2, f + B/2] (step 1.4, optimistic 2050-60; was 1.5 dB copied from the former Ku band); locked at 5.7 E11 (user, 2026-11-20) |
| `scan_max_deg` | 75 | deg | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | scan limit up to scan_break_ghz; kept at step 1.4 |
| `scan_break_ghz` | 14.25 | GHz | V | 2026-10-20 | `radar/rf/radar_model.py`: _band<br>`radar/rf/radar_model.py`: _visible_r_lam_d | The radar: bands and roles; Band model | 5x the S threshold |
| `scan_max_hi_deg` | 70 | deg | V | 2026-10-20 | `radar/rf/radar_model.py`: _band<br>`radar/rf/radar_model.py`: _visible_r_lam_d | The radar: bands and roles; Band model | scan limit above scan_break_ghz, KEPT at step 1.4 (user, option a): with the 0.5 mm gaps the mismatch at the band top and 75 deg is only 1.8 dB per pass, but the skirt of the grating lobe reaches the horizon there and the element pattern (which would attenuate it) is not modelled; revisit when it is |
| `waim_match_deg` | 45 | deg | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | WAIM match angle, same as S (step 1.2) |
| `p_pk_trm_w` | 75 | W | V | 2026-12-12 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | peak power per TRM at the PA OUTPUT (reference plane 1, where the PAE is defined; review 0.3): the PA -> element path is the derived loss TX_chain, [band.<b>.tx] + the shared circulator; reverted to 75.0 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 50.0 in git 025ffb2) |
| `pae_sat` | 0.65 | - | V | 2026-12-12 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | Ku-band PA saturated PAE at pae_duty_ref: today's GaN ~30-45 %, lab ~50-55 %; 0.65 = optimistic 2050-60 chosen by the user (was 0.75 shared with S); GaN-on-diamond TRMs with microchannel cooling (V5.6.0: high power density and efficient heat removal for sustained spaceborne operation under high peak and average load); values = credible but optimistic 2050-2060 assumptions chosen by the user at step 1.3; locked at 5.7 block E (user, 2026-11-20); reverted to 0.65 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 0.58 in git 025ffb2) |
| `pae_t_edge_s` | 1e-07 | s | V | 2026-12-12 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | as S, smaller devices: 0.1 us; -1 % PAE on a 10 us pulse; locked at 5.7 E12 (user, 2026-11-20); reverted to 0.1e-6 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 2e-07 in git 025ffb2) |
| `pae_duty_slope` | 0.08 | - | V | 2026-12-12 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | as S, smaller chips / higher power density: -4.4 % at d = 0.65; locked at 5.7 E12 (user, 2026-11-20); reverted to 0.08 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 0.1 in git 025ffb2) |
| `eta_illum_tx` | 1 | - | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | TX illumination efficiency: uniform, PAs at saturation, as in S (was 0.88 from V5.6.0, which reduced the gain but not the radiated power); sidelobe control by the RX weighting of each volume (step 1.1: TX stays uniform, HPBW 1.035 lambda / D_env) |
| `allowed_roles` | ["CONFIRM", "TRACK"] |  | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | Ku = confirmation / tracking only: radar-software band-use policy, defined with the radar functions and scheduler (3.x / 4.3); PROMOTE removed at step 3.2 (D2, never defined); locked at 5.7 E13 (user, 2026-11-20) |
| `pol_rx_dual` | true |  | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | dual-polarised digital RX (per-TRM ADC), as in S |
| `pol_track_est_loss_db` | 0.05 | dB | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | as S: TRACK looks recombine coherently with the polarisation estimated on the previous looks (step 1.5); detection looks use the computed GLRT loss |
| `pol_loss_single_db` | 3 | dB | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | single-pol RX on a depolarising target, as in S; kept to study a single-pol receiver |
| `trm_supply_w` | 80 | W | V | 2026-12-12 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | continuous supply capacity of one TRM (step 4.1, C1, proposal of step 1.3): mean electrical power within a train and recharge of the buffer between pulses; a waveform beyond it is removed; reverted to 80.0 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 40.0 in git 025ffb2) |
| `rth_fast_k_w` | 0.2 | K/W | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | junction-to-plate thermal resistance of a TRM PA, fast pole (die), Foster network (step 4.2, B1-B3) |
| `tau_fast_s` | 5e-06 | s | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | time constant of the fast pole |
| `rth_slow_k_w` | 0.3 | K/W | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | junction-to-plate thermal resistance, slow pole (diamond spreader) |
| `tau_slow_s` | 0.0005 | s | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | time constant of the slow pole |
| `e_buf_trm_j` | 1.2 | J | V | 2026-12-12 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | per-TRM energy buffer in Ku (was not modelled): tau_max = 0.2 x 1.2 x 0.65 / 75 W = 2.08 ms, same rationale as S (very long pulses for very long range); 0.24 cm3 at 5 J/cm3; locked at 5.7 E12 (user, 2026-11-20); reverted to 1.2 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 0.9 in git 025ffb2) |
| `buffer_max_fraction` | 0.2 | - | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | as S: -0.97 dB at the end of the longest pulse; locked at 5.7 E12 (user, 2026-11-20) |
| `bi_max_mhz` | 200 | MHz | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | Ku instantaneous bandwidth (hardware ceiling); digital per-TRM true-time delay (no beam squint), confirmed in review 0.3 |
| `true_time_delay` | "digital_per_trm" |  | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | as S (step 1.4) |
| `duty_max` | 0.65 | - | V | 2026-12-12 | `radar/rf/radar_model.py`: _band | The radar: bands and roles; Band model | as S (was 0.25): hard limit on pulse trains, also bounds the Ku look search space; eclipsing at 2.1; locked at 5.7 E12 (user, 2026-11-20); reverted to 0.65 on 2026-12-12 (user: the optimistic set before V6.57.0; the 2050 set 0.45 in git 025ffb2) |

Changes of value and of status:

- 2026-10-20 (`e2ebb90`) `allowed_roles`: status V → D
- 2026-10-20 (`c814182`) `buffer_max_fraction`: value 0.5 → 0.2
- 2026-10-20 (`c814182`) `duty_max`: value 0.25 → 0.65
- 2026-10-20 (`c814182`) `e_buf_trm_j`: value 0 → 1.2
- 2026-10-20 (`7099b38`) `edge_derating_db`: value 1.5 → 0.5
- 2026-10-20 (`e2ebb90`) `eta_illum_tx`: value 0.88 → 1
- 2026-10-20 (`e2ebb90`) `pol_loss_single_db`: value 0 → 3
- 2026-10-20 (`e2ebb90`) `pol_rx_dual`: status D → V
- 2026-10-24 (`8720343`) `allowed_roles`: value ["CONFIRM", "PROMOTE", "TRACK"] → ["CONFIRM", "TRACK"]
- 2026-11-20 (`497de02`) `allowed_roles`: status D → V
- 2026-11-20 (`497de02`) `buffer_max_fraction`: status D → V
- 2026-11-20 (`497de02`) `core_hi_ghz`: status D → V
- 2026-11-20 (`497de02`) `core_lo_ghz`: status D → V
- 2026-11-20 (`497de02`) `duty_max`: status D → V
- 2026-11-20 (`497de02`) `e_buf_trm_j`: status D → V
- 2026-11-20 (`497de02`) `edge_derating_db`: status D → V
- 2026-11-20 (`497de02`) `pae_duty_slope`: status D → V
- 2026-11-20 (`497de02`) `pae_sat`: status D → V
- 2026-11-20 (`497de02`) `pae_t_edge_s`: status D → V
- 2026-12-12 (`025ffb2`) `duty_max`: value 0.65 → 0.45
- 2026-12-12 (`8b3492d`) `duty_max`: value 0.45 → 0.65
- 2026-12-12 (`025ffb2`) `e_buf_trm_j`: value 1.2 → 0.9
- 2026-12-12 (`8b3492d`) `e_buf_trm_j`: value 0.9 → 1.2
- 2026-12-12 (`025ffb2`) `p_pk_trm_w`: value 75 → 50
- 2026-12-12 (`8b3492d`) `p_pk_trm_w`: value 50 → 75
- 2026-12-12 (`025ffb2`) `pae_duty_slope`: value 0.08 → 0.1
- 2026-12-12 (`8b3492d`) `pae_duty_slope`: value 0.1 → 0.08
- 2026-12-12 (`025ffb2`) `pae_sat`: value 0.65 → 0.58
- 2026-12-12 (`8b3492d`) `pae_sat`: value 0.58 → 0.65
- 2026-12-12 (`025ffb2`) `pae_t_edge_s`: value 1e-07 → 2e-07
- 2026-12-12 (`8b3492d`) `pae_t_edge_s`: value 2e-07 → 1e-07
- 2026-12-12 (`025ffb2`) `trm_supply_w`: value 80 → 40
- 2026-12-12 (`8b3492d`) `trm_supply_w`: value 40 → 80

## `[band.Ku.losses_db]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `finite_precision` | 0.3 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | Radar equation and loss budget | as S (step 2.1): the weighting / mismatch part of the former DSP 2.0 dB is computed per look; locked at 5.7 E13 (user, 2026-11-20) |
| `S_blockage` | 0.3 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | Radar equation and loss budget | scattering by the S radiators interleaved in the bi-band TRSA (S has Ku_blockage 0.2); locked at 5.7 E13 (user, 2026-11-20) |

Changes of value and of status:

- 2026-11-20 (`497de02`) `S_blockage`: status D → V
- 2026-11-20 (`497de02`) `finite_precision`: status D → V

## `[band.Ku.errors]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `trm_phase_deg` | 1 | deg | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | Other functions: array errors and calibration | random residual phase error per TRM after calibration, 1 sigma (B1, optimistic end; today 2-3 deg) |
| `trm_amp_db` | 0.1 | dB | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | Other functions: array errors and calibration | random residual amplitude error per TRM, 1 sigma (B1, optimistic end; today 0.2-0.3 dB) |
| `trsa_phase_deg` | 0.5 | deg | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | Other functions: array errors and calibration | residual phase error correlated per TRSA (local reference, line lengths), 1 sigma (B2) |
| `trsa_amp_db` | 0.05 | dB | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | Other functions: array errors and calibration | residual amplitude error correlated per TRSA, 1 sigma (B2) |
| `drift_phase_deg_min` | 0.1 | deg/min | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | Other functions: array errors and calibration | thermal phase drift between calibrations, correlated per TRSA (A5; range 0.05-0.5) |
| `drift_amp_db_min` | 0.01 | dB/min | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | Other functions: array errors and calibration | thermal amplitude drift between calibrations, correlated per TRSA (A5) |
| `cal_interval_s` | 300 | s | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | Other functions: array errors and calibration | interval between two calibrations of a face (A2; 10 s to 10 min today, microchannel cooling limits the drift) |
| `cal_duration_s` | 0.05 | s | V | 2026-10-25 | `radar/rf/radar_model.py`: _band | Other functions: array errors and calibration | duration of one calibration of a face (A3; energy neglected, A4); taken from the face's transmit time |

No change of value or of status since the entries were added.

## `[band.Ku.rx]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `rx_chain_w` | 0.1 | W | V | 2026-10-25 | `radar/rf/radar_model.py`: <genexpr><br>`radar/rf/radar_model.py`: _band | Receive chain | receive chain per polarisation channel (LNA, amplifiers, LO distribution), always on (step 4.1, B2) |
| `attenuator_max_db` | 30 | dB | V | 2026-10-25 | `radar/rf/radar_model.py`: (module load)<br>`radar/rf/radar_model.py`: _band | Receive chain | switchable attenuator per look AFTER the LNA (no noise-figure penalty while the echo is strong), for close tracking below the unsaturated range: that range / 10^(A/40) (step 3.3, E3) |
| `attenuator_step_db` | 10 | dB | V | 2026-10-25 | `radar/rf/radar_model.py`: (module load)<br>`radar/rf/radar_model.py`: _band | Receive chain | attenuator steps (step 3.3, E3) |
| `t_ant_k` | 2.8 | K | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | Receive chain | COLD-SKY antenna temperature in Ku: CMB, galactic negligible (step 1.5; was 5 K); the sky in front of the face is added by direction ([sky]) |
| `lna_nf_ref_k` | 320 | K | V | 2026-12-12 | `radar/rf/radar_model.py`: _band | Receive chain | physical temperature at which lna_nf_db holds (was t_phys_frontend_k, physical temperature of the front end, same face as S, median of 290-350 K (4.2); locked at 5.7 block E (user, 2026-11-20)); the front end now sits at the cooling loop temperature (radar_model.frontend_temp_k, 50 C) and the LNA noise temperature scales with it (user 2026-12-12, cooling-limited radar with 150 MWe on the ship) |
| `circulator_loss_db` | 0.45 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | Receive chain | circulator / T-R switch at Ku, median of 0.3-0.6 dB; locked at 5.7 block E (user, 2026-11-20) |
| `limiter_loss_db` | 0.45 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | Receive chain | LNA protection limiter at Ku (75 W TX), median of 0.3-0.6 dB; locked at 5.7 block E (user, 2026-11-20) |
| `pre_lna_line_db` | 0.3 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | Receive chain | filter and lines before the LNA at Ku, median of 0.2-0.4 dB; locked at 5.7 block E (user, 2026-11-20) |
| `lna_nf_db` | 1.15 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | Receive chain | Ku LNA noise figure, median of 0.8-1.5 dB; locked at 5.7 block E (user, 2026-11-20) |
| `lna_gain_db` | 25 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | Receive chain | Ku LNA gain, median of 20-30 dB; locked at 5.7 block E (user, 2026-11-20) |
| `post_lna_nf_db` | 8 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | Receive chain | analog chain after the LNA (down-conversion), median of 6-10 dB; locked at 5.7 block E (user, 2026-11-20) |
| `post_lna_gain_db` | 20 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | Receive chain | gain of the analog chain after the LNA, median of 15-25 dB; locked at 5.7 block E (user, 2026-11-20) |
| `digital_noise_db` | 0.05 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _band | Receive chain | digital processing noise (finite precision), below 0.1 dB; locked at 5.7 block E (user, 2026-11-20) |
| `adc_enob` | 13 | bit | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | Receive chain | as S: per-TRM I/Q ADC, 13 effective bits (optimistic end of 11-13) |
| `adc_fullscale_dbm` | 10 | dBm | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | Receive chain | as S |
| `adc_oversampling` | 1.25 | - | V | 2026-10-21 | `radar/plan/compute.py`: (module load)<br>`radar/rf/radar_model.py`: _band | Receive chain | as S: fs = 1.25 x bi_max_mhz = 250 Msps |
| `clip_backoff_db` | 3 | dB | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | Receive chain | as S |
| `lna_p1db_in_dbm` | 5 | dBm | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | Receive chain | Ku LNA input 1 dB compression (smaller devices than S) |
| `post_lna_op1db_dbm` | 15 | dBm | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | Receive chain | as S; load-time check >= adc_fullscale_dbm + clip_backoff_db |
| `limiter_recovery_s` | 2.5e-08 | s | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | Receive chain | Ku limiter recovery, optimistic end (smaller devices than S); output for the eclipsing model (step 2.1) |
| `preselect_rej_db` | 80 | dB | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | Receive chain | filter before the Ku LNA: rejection of the S band, optimistic end of 40-80 dB |
| `post_rej_db` | 80 | dB | V | 2026-10-21 | `radar/rf/radar_model.py`: _band | Receive chain | down-conversion / anti-alias filtering before the Ku ADC: rejection of the S band |

Changes of value and of status:

- 2026-10-21 (`4bcaa5d`) `t_ant_k`: value 5 → 2.8
- 2026-11-20 (`497de02`) `circulator_loss_db`: status D → V
- 2026-11-20 (`497de02`) `digital_noise_db`: status D → V
- 2026-11-20 (`497de02`) `limiter_loss_db`: status D → V
- 2026-11-20 (`497de02`) `lna_gain_db`: status D → V
- 2026-11-20 (`497de02`) `lna_nf_db`: status D → V
- 2026-11-20 (`497de02`) `post_lna_gain_db`: status D → V
- 2026-11-20 (`497de02`) `post_lna_nf_db`: status D → V
- 2026-11-20 (`497de02`) `pre_lna_line_db`: status D → V

## `[band.Ku.tx]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `harmonic_filter_db` | 0.2 | dB | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | Transmit chain and power budget | harmonic filter after the PA, median (Ku) |
| `cal_coupler_db` | 0.1 | dB | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | Transmit chain and power budget | calibration coupler, median (Ku) |
| `line_to_element_db` | 0.2 | dB | V | 2026-10-20 | `radar/rf/radar_model.py`: _band | Transmit chain and power budget | line and transition to the radiating element, median (Ku) |

No change of value or of status since the entries were added.

## `[sky]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `blind_rise_db` | 10 | dB | V | 2026-10-21 | `radar/rf/sky.py`: (module load) | Receive chain: sky noise | T_sys rise above which a search / confirmation position is blinded (not scanned, reported with the body): separates the Sun in the beam (~15 dB S, ~16 dB Ku) from the Earth (~4 dB S) and the Moon (<= 2.7 dB Ku), step 1.5 |
| `noise_element_pattern` | "cos_front" |  | D | 2026-10-21 | `radar/rf/sky.py`: (module load) | Receive chain: sky noise | element pattern of the noise integral: cos(theta) (projected area, consistent with the gain law), nothing behind the face (ground plane); first step on the open point 'isotropic element' (step 1.5) |
| `gal_ref_ghz` | 2.8 | GHz | V | 2026-10-21 | `radar/rf/sky.py`: (module load) | Receive chain: sky noise | frequency of the three galactic temperatures below (S band), scaled to f by (f / gal_ref_ghz)^-gal_spectral_index |
| `gal_t_high_k` | 0.5 | K | V | 2026-10-21 | `radar/rf/sky.py`: (module load) | Receive chain: sky noise | galactic brightness at high latitude at 2.8 GHz (408 MHz synchrotron x (f / 0.408)^-2.7); already inside t_ant_k, so the rise is T_gal - this |
| `gal_t_plane_k` | 2 | K | V | 2026-10-21 | `radar/rf/sky.py`: (module load) | Receive chain: sky noise | galactic plane away from the centre, 2.8 GHz |
| `gal_t_centre_k` | 8 | K | V | 2026-10-21 | `radar/rf/sky.py`: (module load) | Receive chain: sky noise | towards the galactic centre, diluted in a 1.5 deg beam, 2.8 GHz; also the WORST CASE used everywhere when the mission gives no galactic frame (flagged) |
| `gal_sigma_b_deg` | 3 | deg | V | 2026-10-21 | `radar/rf/sky.py`: (module load) | Receive chain: sky noise | thickness of the plane: T_gal = T_high + (T_plane - T_high) e^-(b/sb)^2 + (T_centre - T_plane) e^-(b/sb)^2 e^-(l/sl)^2 |
| `gal_sigma_l_deg` | 30 | deg | V | 2026-10-21 | `radar/rf/sky.py`: (module load) | Receive chain: sky noise | longitude extent of the central bulge |
| `gal_spectral_index` | 2.5 | - | V | 2026-10-21 | `radar/rf/sky.py`: (module load) | Receive chain: sky noise | between free-free (2.1) and synchrotron (2.7): Ku = S x 0.018 |

No change of value or of status since the entries were added.

## `[sky.tb_k]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `sun` | [100000.0, 12000.0] | K | V | 2026-10-21 | `radar/rf/sky.py`: (module load) | Receive chain: sky noise | quiet-Sun disk at mid cycle (F10.7 ~170 sfu -> 1.0e5 K at 2.8 GHz; ~1e4 K at 14 GHz); bursts = scenario override |
| `sun_quiet` | [45000.0, 10000.0] | K | V | 2026-10-21 | `radar/rf/sky.py`: (module load) | Receive chain: sky noise | solar minimum (F10.7 ~70 sfu) |
| `sun_active` | [150000.0, 15000.0] | K | V | 2026-10-21 | `radar/rf/sky.py`: (module load) | Receive chain: sky noise | solar maximum (F10.7 ~250 sfu) |
| `earth` | [290.0, 290.0] | K | V | 2026-10-21 | `radar/rf/sky.py`: (module load) | Receive chain: sky noise | WORST CASE (emissivity 1); the scenario may say what part of the Earth is seen |
| `earth_ocean` | [110.0, 150.0] | K | V | 2026-10-21 | `radar/rf/sky.py`: (module load) | Receive chain: sky noise | low ocean emissivity in S; atmosphere and clouds in Ku |
| `earth_land` | [270.0, 275.0] | K | V | 2026-10-21 | `radar/rf/sky.py`: (module load) | Receive chain: sky noise | land |
| `moon` | [230.0, 230.0] | K | V | 2026-10-21 | `radar/rf/sky.py`: (module load) | Receive chain: sky noise | disk mean, about +/- 30 K with the phase |

No change of value or of status since the entries were added.

## `[sky.surface]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `earth` | {"radius_km": 6371.0, "gamma_db": [-12.0, -10.0]} | km, dB | V | 2026-10-22 | `radar/rf/environment.py`: (module load)<br>`radar/rf/frames.py`: (module load) | Environment: surfaces | Earth mean of seas and lands (step 2.5, C3) |
| `earth_ocean` | {"radius_km": 6371.0, "gamma_db": [-12.0, -10.0]} | km, dB | V | 2026-10-22 | `radar/rf/environment.py`: (module load)<br>`radar/rf/frames.py`: (module load) | Environment: surfaces | as earth (one Earth mean, step 2.5, C3) |
| `earth_land` | {"radius_km": 6371.0, "gamma_db": [-12.0, -10.0]} | km, dB | V | 2026-10-22 | `radar/rf/environment.py`: (module load)<br>`radar/rf/frames.py`: (module load) | Environment: surfaces | as earth (one Earth mean, step 2.5, C3) |
| `moon` | {"radius_km": 1737.4, "gamma_db": [-11.5, -11.5]} | km, dB | V | 2026-10-22 | `radar/rf/environment.py`: (module load)<br>`radar/rf/frames.py`: (module load) | Environment: surfaces | measured lunar radar albedo ~0.07 at 12.6 and 3.8 cm (step 2.5, C3) |

No change of value or of status since the entries were added.

## `[jamming]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `null_depth_db` | 40 | dB | V | 2026-10-22 | `radar/rf/environment.py`: (module load) | Environment: jammers | adaptive sidelobe nulling of the digital array, optimistic end of 20-40 dB (step 2.5, D4); no null in the main lobe |
| `max_nulled` | 8 | - | V | 2026-10-22 | `radar/rf/environment.py`: (module load) | Environment: jammers | jammers nulled per face at most, the strongest first (step 2.5, D4); compute load at 4.4 |
| `null_min_offset_hpbw` | 1.3 | - | V | 2026-11-20 | `radar/rf/environment.py`: (module load) | Environment: jammers | a jammer is in the sidelobes (nullable) beyond this many RX beamwidths from the beam axis; 5.7 E7 (user, 2026-11-20): 1.0 -> 1.3, about the first null of the RX beam (measured 1.28-1.56 HPBW over the cuts and SLL options): no null in the main lobe |

Changes of value and of status:

- 2026-11-20 (`497de02`) `null_min_offset_hpbw`: value 1 → 1.3

## `[jammers.SOJ_SHIP]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `nature` | "SOJ" |  | V | 2026-10-22 | `radar/rf/environment.py`: _load_jammer_classes | Environment: jammers | stand-off, dedicated electronic-warfare ship (step 2.5, D5) |
| `band.S.erp_dbw_mhz` | 50 | dBW/MHz | V | 2026-10-22 | `radar/rf/environment.py`: _load_jammer_classes | Environment: jammers | 30 kW over 200 MHz, 30 dBi, median 2050-60 (step 2.5, D5) |
| `band.Ku.erp_dbw_mhz` | 50 | dBW/MHz | V | 2026-10-22 | `radar/rf/environment.py`: _load_jammer_classes | Environment: jammers | as S (step 2.5, D5) |

No change of value or of status since the entries were added.

## `[jammers.SOJ_ESCORT]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `nature` | "SOJ" |  | V | 2026-10-22 | `radar/rf/environment.py`: _load_jammer_classes | Environment: jammers | stand-off, armed escort (step 2.5, D5) |
| `band.S.erp_dbw_mhz` | 40 | dBW/MHz | V | 2026-10-22 | `radar/rf/environment.py`: _load_jammer_classes | Environment: jammers | 3 kW over 200 MHz, 30 dBi (step 2.5, D5) |
| `band.Ku.erp_dbw_mhz` | 40 | dBW/MHz | V | 2026-10-22 | `radar/rf/environment.py`: _load_jammer_classes | Environment: jammers | as S (step 2.5, D5) |

No change of value or of status since the entries were added.

## `[jammers.SPJ_SHIP]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `nature` | "SPJ" |  | V | 2026-10-22 | `radar/rf/environment.py`: _load_jammer_classes | Environment: jammers | self-protection of a ship (step 2.5, D5) |
| `band.S.erp_dbw_mhz` | 27 | dBW/MHz | V | 2026-10-22 | `radar/rf/environment.py`: _load_jammer_classes | Environment: jammers | 1 kW over 200 MHz, 20 dBi (step 2.5, D5) |
| `band.Ku.erp_dbw_mhz` | 27 | dBW/MHz | V | 2026-10-22 | `radar/rf/environment.py`: _load_jammer_classes | Environment: jammers | as S (step 2.5, D5) |

No change of value or of status since the entries were added.

## `[jammers.SPJ_POD]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `nature` | "SPJ" |  | V | 2026-10-22 | `radar/rf/environment.py`: _load_jammer_classes | Environment: jammers | expendable pod flying with an RV (step 2.5, D5) |
| `band.S.erp_dbw_mhz` | 10 | dBW/MHz | V | 2026-10-22 | `radar/rf/environment.py`: _load_jammer_classes | Environment: jammers | 30 W over 200 MHz, 15 dBi (step 2.5, D5) |
| `band.Ku.erp_dbw_mhz` | 10 | dBW/MHz | V | 2026-10-22 | `radar/rf/environment.py`: _load_jammer_classes | Environment: jammers | as S (step 2.5, D5) |

No change of value or of status since the entries were added.

## `[jammers.SPJ_RV]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `nature` | "SPJ" |  | V | 2026-10-22 | `radar/rf/environment.py`: _load_jammer_classes | Environment: jammers | self-protection carried by the RV (step 2.5, D5) |
| `band.S.erp_dbw_mhz` | 5 | dBW/MHz | V | 2026-10-22 | `radar/rf/environment.py`: _load_jammer_classes | Environment: jammers | 100 W over 200 MHz, 10 dBi (step 2.5, D5) |
| `band.Ku.erp_dbw_mhz` | 5 | dBW/MHz | V | 2026-10-22 | `radar/rf/environment.py`: _load_jammer_classes | Environment: jammers | as S (step 2.5, D5) |

No change of value or of status since the entries were added.

## `[isolation]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `interface_mode` | "sync" |  | V | 2026-10-21 | `radar/rf/isolation.py`: (module load) | Receive chain: isolation between bands and faces | how faces share a band: sync = common TX / RX cadence of all faces per band (no face receives a band while another transmits it: about 143 dB of isolation would be needed); 'cancel' (active cancellation) is to be revisited with the scheduler (4.3), not implemented |
| `coupling_adjacent_db` | 90 | dB | V | 2026-10-21 | `radar/rf/isolation.py`: (module load) | Receive chain: isolation between bands and faces | total TX power of a face -> one element of an ADJACENT face (normals 80 deg apart, near field, far sidelobes and grazing element pattern), optimistic end of 60-90 dB (EM simulation needed) |
| `coupling_opposite_db` | 120 | dB | V | 2026-10-21 | `radar/rf/isolation.py`: (module load) | Receive chain: isolation between bands and faces | total TX power of a face -> one element of the OPPOSITE face (normals 130 deg apart, hull in between), optimistic end of 90-120 dB |
| `intra_trsa_s_to_ku_db` | -30 | dB | V | 2026-10-21 | `radar/rf/isolation.py`: (module load) | Receive chain: isolation between bands and faces | same TRSA: one S element -> the neighbouring Ku elements (S fundamental and its harmonic), optimistic end of -15..-30 dB |
| `intra_trsa_ku_to_s_db` | -30 | dB | V | 2026-10-21 | `radar/rf/isolation.py`: (module load) | Receive chain: isolation between bands and faces | same TRSA: the Ku TRMs of one S cell (25) -> the S element, optimistic end of -15..-30 dB |
| `desens_margin_db` | 6 | dB | V | 2026-10-21 | `radar/rf/isolation.py`: (module load) | Receive chain: isolation between bands and faces | a leak in the received channel must stay this far below the noise (noise rise ~1 dB at the limit); optimistic (least strict) end of 6-15 dB |
| `lna_block_backoff_db` | 6 | dB | V | 2026-10-21 | `radar/rf/isolation.py`: (module load) | Receive chain: isolation between bands and faces | margin below the LNA input P1dB for a leak outside the channel; optimistic end of 6-15 dB |

No change of value or of status since the entries were added.

## `[targets.ST]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `v_close_mps` | 5000 | m/s | V | 2026-10-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | Standard Target |
| `length_m` | 10 | m | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | reference target size (step 2.4, F) |
| `rotation_dps` | 0.1 | deg/s | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | reference target, stabilised (step 2.4, F): T0 S 3.1 s / Ku 0.6 s |
| `accel_max_mps2` | 0 | m/s2 | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | reference target, no manoeuvre (step 2.4, F) |
| `maneuver_tau_s` | 0 | s | V | 2026-10-25 | `radar/rf/radar_model.py`: _target_class_values | Target models | Singer manoeuvre time constant (step 3.3, A5): reference target, no manoeuvre; 0 = no manoeuvre |
| `aspect_rcs_db` | [[0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]] | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1 (B): RCS vs presentation, rows elevation -90..90 by 30 deg, columns azimuth 0..330 by 30 deg, dB vs the frontal RCS; flat: no aspect dependence known for the class; locked at 5.7 E15 (user, 2026-11-20) |
| `rcs_spread_db` | 0 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1 (B3): RCS spread from one object of the class to another, 1 sigma (3-5 dB proposed; 0 for the Standard Target benchmark); locked at 5.7 E16 (user, 2026-11-20) |
| `depol_spread_db` | 0 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1 (B3): depolarisation spread from one object to another, 1 sigma; locked at 5.7 E16 (user, 2026-11-20) |
| `band.S.rcs_m2` | 1000 | m2 | V | 2026-10-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | Standard Target (same in both bands: continuity of the WF-LRS benchmark) |
| `band.S.fluctuation` | "SW1/2" |  | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | Standard Target, many scatterers (step 2.4, F) |
| `band.S.depol_db` | -10 | dB | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | reference target (step 2.4, F) |
| `band.Ku.rcs_m2` | 1000 | m2 | V | 2026-10-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | Standard Target |
| `band.Ku.fluctuation` | "SW1/2" |  | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | Standard Target, many scatterers (step 2.4, F) |
| `band.Ku.depol_db` | -10 | dB | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | reference target (step 2.4, F) |

Changes of value and of status:

- 2026-11-20 (`497de02`) `aspect_rcs_db`: status D → V
- 2026-11-20 (`497de02`) `depol_spread_db`: status D → V
- 2026-11-20 (`497de02`) `rcs_spread_db`: status D → V

## `[targets.GENERIC]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `v_close_mps` | 10000 | m/s | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | class mean, required by the schema; always overridden by the sector's v_close_* (step 2.4) |
| `length_m` | 3 | m | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | class mean between the small targets (debris 0.5 m, RV / decoy 1.5 m) and ships (100 m), small side (step 2.4) |
| `rotation_dps` | 1 | deg/s | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | class mean between stabilised (0.1 deg/s) and tumbling (10 deg/s) targets: T0 S 1.0 s / Ku 0.20 s (step 2.4) |
| `accel_max_mps2` | 9.80665 | m/s2 | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | 1 g, class mean between ballistic (0) and RV (10 g) (step 2.4) |
| `maneuver_tau_s` | 20 | s | V | 2026-10-25 | `radar/rf/radar_model.py`: _target_class_values | Target models | Singer manoeuvre time constant (step 3.3, A5): class mean between ballistic and RV; 0 = no manoeuvre |
| `aspect_rcs_db` | [[0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]] | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1 (B): RCS vs presentation, rows elevation -90..90 by 30 deg, columns azimuth 0..330 by 30 deg, dB vs the frontal RCS; flat: no aspect dependence known for the class; locked at 5.7 E15 (user, 2026-11-20) |
| `rcs_spread_db` | 5 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1 (B3): RCS spread from one object of the class to another, 1 sigma (3-5 dB proposed; 0 for the Standard Target benchmark); locked at 5.7 E16 (user, 2026-11-20) |
| `depol_spread_db` | 2 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1 (B3): depolarisation spread from one object to another, 1 sigma; locked at 5.7 E16 (user, 2026-11-20) |
| `band.S.rcs_m2` | 1 | m2 | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | required by the schema; always overridden by the sector's rcs_m2 (step 2.4) |
| `band.S.fluctuation` | "SW1/2" |  | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | many scatterers; used only when the sector gives no swerling (step 2.4) |
| `band.S.depol_db` | -10 | dB | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | class mean between specular reflection (-20 dB) and irregular tumbling (-3 dB) (step 2.4) |
| `band.Ku.rcs_m2` | 1 | m2 | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | required by the schema; always overridden by the sector's rcs_m2 (step 2.4) |
| `band.Ku.fluctuation` | "SW1/2" |  | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | many scatterers; used only when the sector gives no swerling (step 2.4) |
| `band.Ku.depol_db` | -10 | dB | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | class mean (step 2.4) |

Changes of value and of status:

- 2026-11-20 (`497de02`) `aspect_rcs_db`: status D → V
- 2026-11-20 (`497de02`) `depol_spread_db`: status D → V
- 2026-11-20 (`497de02`) `rcs_spread_db`: status D → V

## `[targets.RV]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `v_close_mps` | 25000 | m/s | V | 2026-10-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | 15 km/s max LEO crossing + 7 km/s RV terminal + margin |
| `length_m` | 1.5 | m | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | class mean (step 2.4, F) |
| `rotation_dps` | 1 | deg/s | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | class mean, attitude-controlled (step 2.4, F): T0 S 2.0 s / Ku 0.4 s |
| `accel_max_mps2` | 98.0665 | m/s2 | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | 10 g divert, class mean (step 2.4, F) |
| `maneuver_tau_s` | 5 | s | V | 2026-10-25 | `radar/rf/radar_model.py`: _target_class_values | Target models | Singer manoeuvre time constant (step 3.3, A5): divert burns, class mean; 0 = no manoeuvre |
| `init_vt_sigma_mps` | 1000 | m/s | V | 2026-11-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | lever C: 1-sigma transverse velocity per axis at the track birth; an RV that threatens the ship aims at it (user, 27 Oct 2026: 1000 m/s by default, for the test, to adjust); locked at 5.7 E17 (user, 2026-11-20): a homing RV aims at the ship (4 % of v_close, ~10 g x 10 s) |
| `optics_diameter_m` | 0.3 | m | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | IR seeker primary mirror facing the target (GBI-EKV-like concept), class mean of 0.2-0.4 m (step 2.4, K1) |
| `optics_f_ratio` | 1 | - | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | primary f/D, class mean of 0.8-1.5 (step 2.4, K2) |
| `optics_retro_eff` | 0.1 | - | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | fraction retro-reflected by the focal assembly (cat's eye), log mean of 0.01-1 (step 2.4, K3); no RF countermeasure in the class mean (K4: a sector override) |
| `aspect_rcs_db` | [[15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15], [10, 10.72, 12.59, 15, 12.59, 10.72, 10, 10.72, 12.59, 15, 12.59, 10.72], [5, 6.9, 10.72, 15, 10.72, 6.9, 5, 6.9, 10.72, 15, 10.72, 6.9], [0, 5, 10, 15, 10, 5, 0, 5, 10, 15, 10, 5], [5, 6.9, 10.72, 15, 10.72, 6.9, 5, 6.9, 10.72, 15, 10.72, 6.9], [10, 10.72, 12.59, 15, 12.59, 10.72, 10, 10.72, 12.59, 15, 12.59, 10.72], [15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15]] | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1 (B): RCS vs presentation, rows elevation -90..90 by 30 deg, columns azimuth 0..330 by 30 deg, dB vs the frontal RCS; off-nose angle 0/15/30/60/90 deg -> 0/+2/+5/+10/+15 dB (step 3.3 open point), rear mirrored; locked at 5.7 E15 (user, 2026-11-20) |
| `rcs_spread_db` | 3 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1 (B3): RCS spread from one object of the class to another, 1 sigma (3-5 dB proposed; 0 for the Standard Target benchmark); locked at 5.7 E16 (user, 2026-11-20) |
| `depol_spread_db` | 2 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1 (B3): depolarisation spread from one object to another, 1 sigma; locked at 5.7 E16 (user, 2026-11-20) |
| `aspect_policy` | "frontal" |  | V | 2026-10-25 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1: an RV that threatens the ship aims at it, nose and seeker toward the radar (user) |
| `optics_cone_deg` | 5 | deg | V | 2026-10-25 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1 (B4): the seeker optics return only within this half-angle of the nose |
| `optics_in_detection` | false |  | V | 2026-10-28 | `radar/rf/radar_model.py`: _target_class_values | Target models | decision 1a (user): the RV is sized on its body only (detection, confirmation, tracking); its optics stay in the true targets and the class recognition |
| `frontal_depth_m` | 0.3 | m | D | 2026-11-19 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.7, B8 (user, 19 Nov 2026): radial depth of the scatterers seen nose-on (seeker baffle and mirror, flat tank ends, front plate: 0.2-0.4 m on the two RV models shown by the user), used for the frequency decorrelation c / 2L (500 MHz) at the frontal presentation instead of length_m (100 MHz); to refine with a physical-optics run on the 3D models |
| `fluct_fixed_var_frac` | 0.5 | - | D | 2026-11-19 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.7, B8 (user, 19 Nov 2026): share of the fluctuation variance a frequency hop does not decorrelate (the dominant scatterer, mirror or flat front surfaces, varies with the aspect, not the frequency); middle of 0-1, to refine with a physical-optics run on the 3D models |
| `band.S.rcs_m2` | 0.135 | m2 | V | 2026-10-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | body, RCS 0.12-0.15 m2 (mid); the seeker optics are added (frontal total ~1.3 m2) |
| `band.S.fluctuation` | "SW3/4" |  | V | 2026-11-19 | `radar/rf/radar_model.py`: _target_class_values | Target models | a sum of scatterers with one dominant (step 2.4, K): the seeker mirror in its baffle, a priori, competing nose-on with the flat front surfaces (tank ends, front plate) on some designs; the body alone (optics_in_detection false) keeps the law (user, step 5.7 B8, 19 Nov 2026) |
| `band.S.depol_db` | -20 | dB | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | specular return of the mirror keeps the linear polarisation (step 2.4, K) |
| `band.Ku.rcs_m2` | 0.135 | m2 | V | 2026-10-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | body; the seeker optics are added (frontal total ~14 m2) |
| `band.Ku.fluctuation` | "SW3/4" |  | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | one dominant scatterer (the seeker mirror) (step 2.4, K) |
| `band.Ku.depol_db` | -20 | dB | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | specular return of the mirror (step 2.4, K) |

No change of value or of status since the entries were added.

## `[targets.SHIP]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `v_close_mps` | 5000 | m/s | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | class mean (step 2.4, F) |
| `length_m` | 100 | m | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | class mean (step 2.4, F) |
| `rotation_dps` | 0.1 | deg/s | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | class mean (step 2.4, F): T0 S 0.3 s / Ku 0.06 s |
| `accel_max_mps2` | 9.80665 | m/s2 | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | 1 g, class mean (step 2.4, F) |
| `maneuver_tau_s` | 60 | s | V | 2026-10-25 | `radar/rf/radar_model.py`: _target_class_values | Target models | Singer manoeuvre time constant (step 3.3, A5): slow turns, class mean; 0 = no manoeuvre |
| `aspect_rcs_db` | [[10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10], [6.67, 7.15, 8.39, 10, 8.39, 7.15, 6.67, 7.15, 8.39, 10, 8.39, 7.15], [3.33, 4.6, 7.15, 10, 7.15, 4.6, 3.33, 4.6, 7.15, 10, 7.15, 4.6], [0, 3.33, 6.67, 10, 6.67, 3.33, 0, 3.33, 6.67, 10, 6.67, 3.33], [3.33, 4.6, 7.15, 10, 7.15, 4.6, 3.33, 4.6, 7.15, 10, 7.15, 4.6], [6.67, 7.15, 8.39, 10, 8.39, 7.15, 6.67, 7.15, 8.39, 10, 8.39, 7.15], [10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10]] | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1 (B): RCS vs presentation, rows elevation -90..90 by 30 deg, columns azimuth 0..330 by 30 deg, dB vs the frontal RCS; 0 dB nose-on to +10 dB broadside (step 3.3 open point), linear in the off-nose angle, rear mirrored; locked at 5.7 E15 (user, 2026-11-20) |
| `rcs_spread_db` | 3 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1 (B3): RCS spread from one object of the class to another, 1 sigma (3-5 dB proposed; 0 for the Standard Target benchmark); locked at 5.7 E16 (user, 2026-11-20) |
| `depol_spread_db` | 2 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1 (B3): depolarisation spread from one object to another, 1 sigma; locked at 5.7 E16 (user, 2026-11-20) |
| `band.S.rcs_m2` | 300 | m2 | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | FRONTAL RCS, class mean (user, step 2.4; the lateral RCS is 3000 m2) |
| `band.S.fluctuation` | "SW1/2" |  | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | many scatterers (step 2.4, F) |
| `band.S.depol_db` | -6 | dB | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | complex structure, class mean (step 2.4, F) |
| `band.Ku.rcs_m2` | 300 | m2 | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | FRONTAL RCS, class mean (user, step 2.4) |
| `band.Ku.fluctuation` | "SW1/2" |  | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | many scatterers (step 2.4, F) |
| `band.Ku.depol_db` | -6 | dB | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | complex structure, class mean (step 2.4, F) |

Changes of value and of status:

- 2026-10-22 (`008d583`) `v_close_mps`: status D → V
- 2026-11-20 (`497de02`) `aspect_rcs_db`: status D → V
- 2026-11-20 (`497de02`) `depol_spread_db`: status D → V
- 2026-11-20 (`497de02`) `rcs_spread_db`: status D → V

## `[targets.DEBRIS]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `v_close_mps` | 15000 | m/s | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | max LEO crossing speed, class mean (step 2.4, F) |
| `length_m` | 0.5 | m | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | class mean (step 2.4, F) |
| `rotation_dps` | 10 | deg/s | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | tumbling, class mean (step 2.4, F): T0 S 0.6 s / Ku 0.12 s |
| `accel_max_mps2` | 0 | m/s2 | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | unpowered (step 2.4, F) |
| `maneuver_tau_s` | 0 | s | V | 2026-10-25 | `radar/rf/radar_model.py`: _target_class_values | Target models | Singer manoeuvre time constant (step 3.3, A5): unpowered; 0 = no manoeuvre |
| `aspect_rcs_db` | [[0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]] | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1 (B): RCS vs presentation, rows elevation -90..90 by 30 deg, columns azimuth 0..330 by 30 deg, dB vs the frontal RCS; flat: no aspect dependence known for the class; locked at 5.7 E15 (user, 2026-11-20) |
| `rcs_spread_db` | 5 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1 (B3): RCS spread from one object of the class to another, 1 sigma (3-5 dB proposed; 0 for the Standard Target benchmark); locked at 5.7 E16 (user, 2026-11-20) |
| `depol_spread_db` | 2 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1 (B3): depolarisation spread from one object to another, 1 sigma; locked at 5.7 E16 (user, 2026-11-20) |
| `band.S.rcs_m2` | 0.01 | m2 | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | class mean (step 2.4, F) |
| `band.S.fluctuation` | "SW1/2" |  | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | irregular, many scatterers (step 2.4, F) |
| `band.S.depol_db` | -3 | dB | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | irregular tumbling shape (step 2.4, F) |
| `band.Ku.rcs_m2` | 0.01 | m2 | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | class mean (step 2.4, F) |
| `band.Ku.fluctuation` | "SW1/2" |  | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | irregular, many scatterers (step 2.4, F) |
| `band.Ku.depol_db` | -3 | dB | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | irregular tumbling shape (step 2.4, F) |

Changes of value and of status:

- 2026-11-20 (`497de02`) `aspect_rcs_db`: status D → V
- 2026-11-20 (`497de02`) `depol_spread_db`: status D → V
- 2026-11-20 (`497de02`) `rcs_spread_db`: status D → V

## `[targets.DECOY]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `v_close_mps` | 25000 | m/s | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | flies with the RV it covers (step 2.4, F) |
| `length_m` | 1.5 | m | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | class mean (step 2.4, F) |
| `rotation_dps` | 0.5 | deg/s | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | class mean (step 2.4, F): T0 S 4.1 s / Ku 0.8 s |
| `accel_max_mps2` | 0 | m/s2 | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | unpowered (step 2.4, F) |
| `maneuver_tau_s` | 5 | s | V | 2026-10-25 | `radar/rf/radar_model.py`: _target_class_values | Target models | Singer manoeuvre time constant (step 3.3, A5): flies with the RV it covers (no effect: accel_max 0); 0 = no manoeuvre |
| `aspect_rcs_db` | [[0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]] | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1 (B): RCS vs presentation, rows elevation -90..90 by 30 deg, columns azimuth 0..330 by 30 deg, dB vs the frontal RCS; flat: no aspect dependence known for the class; locked at 5.7 E15 (user, 2026-11-20) |
| `rcs_spread_db` | 3 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1 (B3): RCS spread from one object of the class to another, 1 sigma (3-5 dB proposed; 0 for the Standard Target benchmark); locked at 5.7 E16 (user, 2026-11-20) |
| `depol_spread_db` | 2 | dB | V | 2026-11-20 | `radar/rf/radar_model.py`: _target_class_values | Target models | step 5.1 (B3): depolarisation spread from one object to another, 1 sigma; locked at 5.7 E16 (user, 2026-11-20) |
| `band.S.rcs_m2` | 0.135 | m2 | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | imitates the RV body, without its optical return (step 2.4, K5: a decoy imitating the optics is a sector override) |
| `band.S.fluctuation` | "SW0" |  | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | balloon, steady (step 2.4, F) |
| `band.S.depol_db` | -20 | dB | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | smooth balloon (step 2.4, F) |
| `band.Ku.rcs_m2` | 0.135 | m2 | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | imitates the RV body (step 2.4, K5) |
| `band.Ku.fluctuation` | "SW0" |  | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | balloon, steady (step 2.4, F) |
| `band.Ku.depol_db` | -20 | dB | V | 2026-10-22 | `radar/rf/radar_model.py`: _target_class_values | Target models | smooth balloon (step 2.4, F) |

Changes of value and of status:

- 2026-11-20 (`497de02`) `aspect_rcs_db`: status D → V
- 2026-11-20 (`497de02`) `depol_spread_db`: status D → V
- 2026-11-20 (`497de02`) `rcs_spread_db`: status D → V

## `[confirmation]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `bias_mrad` | 0.5 | mrad | V | 2026-12-13 | `radar/rf/radar_model.py`: calibration_checks<br>`radar/track/tracking.py`: (module load) | Confirmation and active tracking in Ku | residual S/Ku alignment bias per axis, as an ABSOLUTE angle (direction cosines, i.e. constant across scan). User 13 Dec 2026: 1.1 -> 0.5 mrad, the tile quality and the calibrations on targets of opportunity (stars, the Moon's limb, known satellites, the own launched RVs) bring it down; Claude's comment: 0.5 mrad is 0.029 deg per axis, 1/60 of the S beamwidth and 1/10 of the Ku one; at 2000 km, 1.4 km of track offset (was 3.1 km); credible for a calibrated phased array with a stiff, thermally controlled tile, the floor being the S/Ku boresight registration and the thermal drift between calibrations (it stays a constant offset of every track that no filter removes). Was 1.1 mrad (1/20 of the S beamwidth at 2.8 GHz, 20 Oct 2026) |
| `confirm_attempts` | 2 | - | V | 2026-11-20 | `radar/track/tracking.py`: (module load) | Confirmation and active tracking in Ku | K3 (return on 3.2 from step 5.4, user, 27 Oct 2026): confirmations of one detection at most, the later ones on other Ku frequencies with the same angle error; replaces p_min 0.98 (V), now derived from tracking.p_track_fail_max x chain_split (K5); locked at 5.7 block E (user, 2026-11-20) |
| `confirm_attempts_max` | 3 | - | V | 2026-11-20 | `radar/track/tracking.py`: (module load) | Confirmation and active tracking in Ku | K9 (a) (user, 27 Oct 2026): up to this many attempts when confirm_attempts does not reach confirm_p_min (weak first detections); locked at 5.7 block E (user, 2026-11-20) |
| `fa_r4_mean` | 0.2 | - | V | 2026-10-20 | `radar/track/tracking.py`: (module load) | Confirmation and active tracking in Ku | false alarm's Ku look sized for the threat: mean of (R/R_det)^4 = 1/5 exactly, assuming false alarms uniform in range over [0, R_det] |

Changes of value and of status:

- 2026-10-20 (`e2ebb90`) `fa_r4_mean`: status D → V
- 2026-11-20 (`497de02`) `confirm_attempts`: status D → V
- 2026-11-20 (`497de02`) `confirm_attempts_max`: status D → V
- 2026-12-13 (`2e11671`) `bias_mrad`: value 1.1 → 0.5

## `[tracking]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `angle_zone_sigmas` | 4 | sigma | V | 2026-10-19 | `radar/track/tracking.py`: (module load)<br>`radar/track/trackmodel.py`: rm_zone_sigmas | Confirmation and active tracking in Ku | angular zone opening = full width at +/-2 sigma (convention); confirmed in review 0.3 |
| `p_max` | 0 | - | V | 2026-10-25 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | Singer: probability of the maximum acceleration (A4: sigma_m^2 = a_max^2 / 3 (1 + 4 p_max - p0); median, not the worst case) |
| `p0` | 0 | - | V | 2026-10-25 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | Singer: probability of no acceleration (A4) |
| `process_noise_floor_mps2` | 0.01 | m/s2 | V | 2026-10-25 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | minimum random acceleration of every target, ill-modelled relative dynamics (A6); time constant tool.tracking.floor_tau_s for a non-manoeuvring class |
| `pd_update` | 0.9 | - | V | 2026-10-25 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | Pd of one track update look (B5); mission setting later |
| `p_loss_max` | 0.01 | - | V | 2026-11-20 | `radar/plan/margin.py`: (module load)<br>`radar/track/tracking.py`: (module load) | Confirmation and active tracking in Ku | saturation floor of a track: longest update period where the loss probability per update stays at or below this (step 5.2 P7, C1, user 26 Oct 2026); locked at 5.7 block E (user, 2026-11-20) |
| `n_miss_lost` | 3 | - | V | 2026-10-25 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | track lost after this many consecutive missed updates (B7, Markov chain) |
| `vel_bank_sigmas` | 3 | sigma | V | 2026-10-25 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | velocity bank of a track look over +/- this x the predicted radial-velocity sigma (B3) |
| `accel_bank_sigmas` | 3 | sigma | V | 2026-10-25 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | acceleration bank of a track look over +/- this x the predicted acceleration sigma (E1) |
| `init_vel_sigma_frac` | 0.333333 | - | V | 2026-10-25 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | initial transverse-velocity sigma = this x v_close of the class (C1, prudent bound) |
| `init_conv_frac` | 0.1 | - | V | 2026-10-25 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | initiation ends when every A7 accuracy is within this fraction of its steady-state value (C3) |
| `init_pointing_max_hpbw` | 0.3 | HPBW | V | 2026-11-20 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | fast initiation: each interval the longest keeping the predicted pointing error (1 sigma per axis) under this many Ku beamwidths, between round trip + processing and the period (user, step 5.4 M3 -> return on 3.3); locked at 5.7 block E (user, 2026-11-20) |
| `pd_init` | 0.99 | - | V | 2026-11-20 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | lever B: Pd of an initiation look at its pointing law (the cheapest look reaching it is a frequency-agile train for a fluctuating target: lever A); proposed for the test, to adjust (step 5.4 M3 -> return on 3.3); locked at 5.7 E14 (user, 2026-11-20) |
| `init_research_sigmas` | 3 | sigma | V | 2026-11-20 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | lever D (D2): after a miss in an initiation, a local re-search covers the predicted error up to this many sigmas per axis (user, 27 Oct 2026); locked at 5.7 block E (user, 2026-11-20) |
| `init_research_max_beams` | 37 | - | V | 2026-11-20 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | lever D (D3): beams of a re-search at most (3 hexagonal rings); beyond, the centre is covered and the coverage counted (user, 27 Oct 2026); locked at 5.7 block E (user, 2026-11-20) |
| `pd_research` | 0.999 | - | V | 2026-11-20 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | lever D (user, 27 Oct 2026): Pd of one beam of a re-search, the target anywhere in its cell; locked at 5.7 block E (user, 2026-11-20) |
| `init_research_attempts` | 4 | - | V | 2026-11-20 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | lever D (D4): re-searches in a row without a detection before the initiation is lost (user, 27 Oct 2026: 2, then 4 after the trial); locked at 5.7 block E (user, 2026-11-20) |
| `p_track_fail_max` | 0.001 | - | V | 2026-10-27 | `radar/track/tracking.py`: (module load)<br>`radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | requirement of the user (27 Oct 2026): a true object first detected is almost never left without a track; probability that the chain detection > confirmation > established track fails, at most this |
| `chain_split` | 0.5 | - | V | 2026-11-20 | `radar/track/tracking.py`: (module load) | Confirmation and active tracking in Ku | K5 (user, 27 Oct 2026): share of p_track_fail_max left to the confirmation; the default confirm_p_min is 1 - chain_split x p_track_fail_max (0.9995), the initiation keeps the rest; locked at 5.7 block E (user, 2026-11-20) |
| `angle_floor_mrad` | 0.05 | mrad | V | 2026-10-25 | `radar/rf/radar_model.py`: calibration_checks<br>`radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | angle measurement floor per axis, in quadrature (calibration, TRM phase errors, panel deformation; E4; median value, the optimistic end 0.02 was offered) |
| `range_floor_m` | 0.05 | m | V | 2026-10-25 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | range measurement floor, in quadrature (clock, calibration; E5) |
| `vr_floor_mps` | 0.01 | m/s | V | 2026-10-25 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | radial-velocity measurement floor, in quadrature (oscillator stability; E6) |
| `p_discrimination` | 0.95 | - | V | 2026-10-25 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | probability of correct RV / decoy discrimination asked of a track (F2); mission setting later |
| `deception_verify_rate` | 1 | - | V | 2026-11-20 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | verification looks per track update when the sector's self-protection jammer is declared deceptive (F7); value proposed, to confirm; locked at 5.7 E14 (user, 2026-11-20) |
| `polar_switch_loss_db` | 0.15 | dB | V | 2026-10-25 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | extra TX chain loss of the e_u / e_v polarisation switching option (F5, step 1.2 estimate 0.1-0.2 dB) |
| `faraday_uncert_frac` | 0.2 | - | V | 2026-11-20 | `radar/track/trackmodel.py`: (module load) | Confirmation and active tracking in Ku | uncertainty of the predicted Faraday rotation, fraction of the rotation (F4): systematic error of the depolarisation index without polarisation switching; value proposed, to confirm; locked at 5.7 E14 (user, 2026-11-20) |

Changes of value and of status:

- 2026-11-20 (`497de02`) `chain_split`: status D → V
- 2026-11-20 (`497de02`) `deception_verify_rate`: status D → V
- 2026-11-20 (`497de02`) `faraday_uncert_frac`: status D → V
- 2026-11-20 (`497de02`) `init_pointing_max_hpbw`: status D → V
- 2026-11-20 (`497de02`) `init_research_attempts`: status D → V
- 2026-11-20 (`497de02`) `init_research_max_beams`: status D → V
- 2026-11-20 (`497de02`) `init_research_sigmas`: status D → V
- 2026-11-20 (`497de02`) `p_loss_max`: status D → V
- 2026-11-20 (`497de02`) `pd_init`: status D → V
- 2026-11-20 (`497de02`) `pd_research`: status D → V

## `[threat]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `lam` | 0.5 | - | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: capability C = (1 - lam) x expected class weight + lam x weight of the worst plausible class |
| `p_min` | 0.2 | - | D | 2026-12-09 | `cms/cms.py`: (module load)<br>`cms/threat.py`: _p<br>`radar/track/trackfile.py`: sizing_class | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: a class is plausible (enters the worst-class term) from this probability |
| `manoeuvre_z0` | 3 | sigma | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: manoeuvre cue f = 0 below this \|a\| / sigma_a |
| `manoeuvre_z1` | 6 | sigma | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: manoeuvre cue f = 1 above this \|a\| / sigma_a, linear between |
| `b_manoeuvre` | 0.6 | - | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: strength of the manoeuvre cue in the intent (noisy OR) |
| `b_jamming` | 0.8 | - | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: strength of the cue: jamming emitted in the track's direction |
| `b_separation` | 0.5 | - | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: strength of the separation cue (mother and daughter tracks) |
| `tau_separation_s` | 60 | s | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: separation cue f = exp(-t since the event / this) |
| `b_hostile_origin` | 0.7 | - | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: strength of the cue: launched from a known hostile ship or body (CMS) |
| `d0_km` | 50 | km | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: proximity P = 1 / (1 + (d* / d0)^2) of the prudent passing distance d* |
| `t0_s` | 300 | s | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: urgency U = 1 / (1 + t_cpa / t0) of the time to the closest approach |
| `k_sigma` | 2 | sigma | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: prudent passing distance d* = d_cpa - k_sigma x sigma of d_cpa |
| `rho_open` | 0.2 | - | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: opportunity of an opening track = rho_open x proximity of its present distance |
| `a_capability` | 0.333333 | - | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: exponent of C in the weighted geometric mean (the three exponents add up to 1) |
| `a_intent` | 0.333333 | - | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: exponent of I in the weighted geometric mean |
| `a_opportunity` | 0.333333 | - | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: exponent of O in the weighted geometric mean |
| `floor_capability` | 0.05 | - | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: floor of C in the score |
| `floor_intent` | 0.05 | - | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: floor of I in the score |
| `floor_opportunity` | 0.05 | - | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: floor of O in the score |
| `s_kill_assessment` | 0.8 | - | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: score at least this while a kill assessment is in progress |
| `s_friend_cap` | 0.1 | - | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: score of a friendly or neutral track at most this (unless on a collision course) |
| `d_collision_km` | 1 | km | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: collision course: closing with a prudent passing distance below this (lifts the friendly cap) |
| `n_levels` | 10 | - | D | 2026-12-09 | `cms/threat.py`: n_levels | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: threat levels L0 to L(n-1), level k for S in [k/n, (k+1)/n) (user: 10) |
| `hysteresis` | 0.03 | - | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: a track changes level only when S passes the threshold by this |
| `kappa` | 0.05 | - | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: cut-off: a track is cut when its cost (max of the Ku time and energy fractions of its face) exceeds kappa x S |
| `s_drop` | 0.1 | - | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: cut-off: a track is cut when S stays below this for t_drop_s |
| `t_drop_s` | 30 | s | D | 2026-12-09 | `cms/threat.py`: _p | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: cut-off: duration of the low threat before a track is cut |
| `protected_from_level` | 8 | - | D | 2026-12-09 | `cms/threat.py`: protected | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: tracks of this level and above (and designated ones) are never cut but by leaving the domain of interest |
| `peak_level` | 6 | - | D | 2026-12-09 | `infra/mission.py`: peak_level_of | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: threat level of the targets of the peak sizing check of a volume (n_targets_peak, no track present), a volume may set its own peak_level |

No change of value or of status since the entries were added.

## `[threat.level_L0]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `period_s` | 20 | s | D | 2026-12-09 | `cms/threat.py`: _level_section | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: update period of a track of level L0 |
| `angle_zone_deg` | 1 | deg | D | 2026-12-09 | `cms/threat.py`: _level_section | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: angular uncertainty zone, full width at +/-2 sigma of a track of level L0 |
| `range_acc_m` | 200 | m | D | 2026-12-09 | `cms/threat.py`: _level_section | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: range accuracy, 1 sigma of a track of level L0 |
| `vr_acc_mps` | 50 | m/s | D | 2026-12-09 | `cms/threat.py`: _level_section | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: radial-velocity accuracy, 1 sigma of a track of level L0 |
| `pd_update` | 0.8 | - | D | 2026-12-09 | `cms/threat.py`: _level_section | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: Pd of one update look of a track of level L0 |

No change of value or of status since the entries were added.

## `[threat.level_L9]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `period_s` | 0.5 | s | D | 2026-12-09 | `cms/threat.py`: _level_section | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: update period of a track of level L9 |
| `angle_zone_deg` | 0.1 | deg | D | 2026-12-09 | `cms/threat.py`: _level_section | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: angular uncertainty zone, full width at +/-2 sigma of a track of level L9 |
| `range_acc_m` | 5 | m | D | 2026-12-09 | `cms/threat.py`: _level_section | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: range accuracy, 1 sigma of a track of level L9 |
| `vr_acc_mps` | 2 | m/s | D | 2026-12-09 | `cms/threat.py`: _level_section | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: radial-velocity accuracy, 1 sigma of a track of level L9 |
| `pd_update` | 0.95 | - | D | 2026-12-09 | `cms/threat.py`: _level_section | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: Pd of one update look of a track of level L9 |

No change of value or of status since the entries were added.

## `[threat.level_L10]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `period_s` | 0.1 | s | D | 2026-12-12 | `cms/threat.py`: _level_section | — | SK-F framing accepted by the user (12 Dec 2026), Tracking_domain_specification.md section 6: L10 = L9 with an update period of 0.1 s, close hostile RVs; removed if too costly |

No change of value or of status since the entries were added.

## `[threat.class_weight]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `DEBRIS` | 0.1 | - | D | 2026-12-09 | `cms/threat.py`: class_weights | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: capability weight of the class DEBRIS |
| `DECOY` | 0.1 | - | D | 2026-12-09 | `cms/threat.py`: class_weights | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: capability weight of the class DECOY |
| `GENERIC` | 0.3 | - | D | 2026-12-09 | `cms/threat.py`: class_weights | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: capability weight of the class GENERIC |
| `ST` | 0.3 | - | D | 2026-12-09 | `cms/threat.py`: class_weights | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: capability weight of the class ST |
| `SHIP` | 0.5 | - | D | 2026-12-09 | `cms/threat.py`: class_weights | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: capability weight of the class SHIP |
| `RV` | 1 | - | D | 2026-12-09 | `cms/threat.py`: class_weights | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: capability weight of the class RV |

No change of value or of status since the entries were added.

## `[threat.identity_weight]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `friendly` | 0.05 | - | D | 2026-12-09 | `cms/threat.py`: identity_weights | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: intent weight of the identity friendly |
| `neutral` | 0.05 | - | D | 2026-12-09 | `cms/threat.py`: identity_weights | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: intent weight of the identity neutral |
| `pending` | 0.4 | - | D | 2026-12-09 | `cms/threat.py`: identity_weights | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: intent weight of the identity pending |
| `unknown` | 0.5 | - | D | 2026-12-09 | `cms/threat.py`: identity_weights | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: intent weight of the identity unknown |
| `suspect` | 0.75 | - | D | 2026-12-09 | `cms/threat.py`: identity_weights | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: intent weight of the identity suspect |
| `hostile` | 1 | - | D | 2026-12-09 | `cms/threat.py`: identity_weights | — | 6.4-DI threat model, first value proposed and accepted wholesale by the user (9 Dec 2026), refined after the MVP: intent weight of the identity hostile |

No change of value or of status since the entries were added.

## `[cms]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `period_s` | 1 | s | D | 2026-12-12 | `cms/cms.py`: (module load) | — | SK-F framing accepted by the user (12 Dec 2026), Tracking_domain_specification.md section 6: the CMS evaluates the tracks every this |
| `latency_s` | 0.1 | s | D | 2026-12-12 | `cms/cms.py`: (module load) | — | SK-F framing accepted by the user (12 Dec 2026), Tracking_domain_specification.md section 6: its levels reach the radar this long after the evaluation |
| `start_level` | 4 | - | D | 2026-12-12 | `cms/cms.py`: (module load) | — | SK-F framing accepted by the user (12 Dec 2026), Tracking_domain_specification.md section 6: level of a new track until the CMS's first answer (active Ku, prudent) |
| `l10_range_km` | 100 | km | D | 2026-12-12 | `cms/cms.py`: (module load) | — | SK-F framing accepted by the user (12 Dec 2026), Tracking_domain_specification.md section 6: provisional CMS rule: a track at L9, RV plausible, closer than this ... |
| `l10_tcpa_s` | 10 | s | D | 2026-12-12 | `cms/cms.py`: (module load) | — | SK-F framing accepted by the user (12 Dec 2026), Tracking_domain_specification.md section 6: ... or reaching its closest approach within this, is given L10 |
| `l10_class` | "RV" | - | D | 2026-12-12 | `cms/cms.py`: (module load) | — | SK-F framing accepted by the user (12 Dec 2026), Tracking_domain_specification.md section 6: the class whose plausibility (threat.p_min) the L10 rule asks |
| `class_floor` | 0.01 | - | D | 2026-12-12 | `cms/cms.py`: (module load) | — | G2 (user, 12 Dec 2026): the CMS's least probability of a class of the library (never excluded for good) |
| `class_meas_sd_db` | 1 | dB | D | 2026-12-12 | `cms/cms.py`: (module load) | — | G2: the spread of the radar's RCS measures of a steady target (estimate noise), added to a class's fluctuation spread |
| `class_eps` | 0.01 | - | D | 2026-12-12 | `cms/cms.py`: (module load) | — | G2: likelihood of a class a cue rules out (a manoeuvre for an unpowered class, a speed above its v_close): the chi-square test's false alarm rate |
| `sep_km` | 5 | km | D | 2026-12-12 | `cms/cms.py`: (module load) | — | G3 (user, 12 Dec 2026): a track born within this distance of a tracked one is a separation (mother and daughter: the separation cue on both) |
| `sep_window_s` | 10 | s | D | 2026-12-12 | `cms/cms.py`: (module load) | — | G3 (user, 12 Dec 2026): a track is a separation's daughter only when the CMS first sees it within this time of its birth |
| `default_identity` | "pending" | - | V | 2026-12-13 | `cms/cms.py`: (module load) | — | user, 13 Dec 2026: no CMS identification rule nor operator interface yet. A track is by definition pending as long as neither the CMS nor the operator has adopted another identity; unknown is a result of the identification process, never carried by an object that has not been through it (track and plots drawn yellow); a threat.identity_weight key (was unknown, G3 12 Dec 2026) |
| `class_excluded` | ["ST"] | - | V | 2026-12-13 | `cms/cms.py`: (module load) | — | user, 13 Dec 2026: classes of the target library the CMS never proposes; ST (standard target) is a simulation and test object, not a class the radar can meet |
| `ort_level` | 6 | - | D | 2026-12-16 | — | — | ORT (own RV track, user 16 Dec 2026, proposal O1-O9 accepted): the fixed level of a track of an RV the ownship fired: tracked in Ku with this level's parameters, never the top level nor L10; its level is not computed (no threat score) |
| `ort_window_s` | 30 | s | D | 2026-12-16 | — | — | ORT (own RV track, user 16 Dec 2026, proposal O1-O9 accepted): a track is one of an own launch's RVs when born at most this long after the launch (the time to confirm a track after the ejection and the motor's ignition) |
| `ort_range_km` | 300 | km | D | 2026-12-16 | — | — | ORT (own RV track, user 16 Dec 2026, proposal O1-O9 accepted): ... closer to the ship than this at the CMS's first sight (a powered RV is about 230 km out 30 s after its launch) |
| `ort_block_side` | true | - | D | 2026-12-16 | — | — | ORT (own RV track, user 16 Dec 2026, proposal O1-O9 accepted): ... and on the side of the launch block (ship y of the sign of the block +Y / -Y; a launch with block auto: not checked); false: the side not checked |
| `ort_class` | "RV" | - | D | 2026-12-16 | — | — | ORT (own RV track, user 16 Dec 2026, O5): the class the system gives an own RV track (its characterisation imposed, not the CMS's) |

Changes of value and of status:

- 2026-12-13 (`6b48d9f`) `default_identity`: value "unknown" → "pending"
- 2026-12-14 (`41bccf5`) `l10_class`: value "KKV" → "RV"

## `[ownship]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `name` | "NISO-03 SA-225 Nemesis" |  | V | 2026-12-13 | `ui/common/sim_view.py`: shown_ship_name | — | the specific ship's name (user, 2026-12-13) |
| `code` | "NE" |  | V | 2026-12-13 | `ui/common/sim_view.py`: (module load) | — | two-letter ship code, the prefix of the track numbers AAxxxx (user, 2026-12-13) |

No change of value or of status since the entries were added.

## `[ship]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `model_path` | "assets/models/LP_NISO.obj" |  | V | 2026-10-22 | `radar/rf/environment.py`: (module load) | The radar: faces and geometry; Environment: spacecraft structure | low-poly 3D model of the ship, reference geometry (user, 2026-10-22); path relative to the application folder |
| `model_nose_axis` | "-Z" |  | V | 2026-10-22 | `radar/rf/environment.py`: (module load)<br>`radar/rf/environment.py`: ship_fingerprint | The radar: faces and geometry; Environment: spacecraft structure | the nose of the model is toward its -Z (radiator wings toward +Z); the ship frame is the model turned 180 deg about X |
| `model_array_station_z_m` | -59.298 | m | V | 2026-10-22 | `radar/rf/environment.py`: (module load)<br>`radar/rf/environment.py`: ship_fingerprint<br>`radar/track/repoint.py`: (module load) | The radar: faces and geometry; Environment: spacecraft structure | model z of the front-face centres of the four radar panels (octagons, 25 deg tilt), the z = 0 of the ship frame |
| `length_m` | 149.46 | m | V | 2026-10-22 | `radar/rf/environment.py`: _check_ship<br>`radar/rf/geometry.py`: (module load) | The radar: faces and geometry; Environment: spacecraft structure | overall length of the 3D model (user, 2026-10-22; was 136.4 m from the former drawing); checked against the model (1 %) |
| `model_cg_z_m` | 0 | m | V | 2026-10-30 | `radar/rf/environment.py`: (module load)<br>`radar/track/repoint.py`: (module load) | The radar: faces and geometry; Environment: spacecraft structure | model z of the centre of gravity, the point about which the ship turns and that follows the orbit: 50 % of the length, on the axis, under the four laser turrets; fixed as a first approach (user, 2026-10-30) |
| `hull_diameter_m` | 17.22 | m | V | 2026-10-22 | `radar/rf/environment.py`: _check_ship | The radar: faces and geometry; Environment: spacecraft structure | max diameter of the hull body of the 3D model (its longest connected piece, r 8.612 m near the aft end; was 16.8 m); checked against the model (1 %) |
| `width_m` | 74.68 | m | V | 2026-10-22 | `radar/rf/environment.py`: _check_ship | The radar: faces and geometry; Environment: spacecraft structure | max overall width of the 3D model (radiator wing tips, +/- 37.34 m; was 76.5 m); checked against the model (1 %) |
| `array_radius_m` | 5.248 | m | V | 2026-10-22 | `radar/rf/environment.py`: (module load)<br>`radar/rf/environment.py`: ship_fingerprint | The radar: faces and geometry; Environment: spacecraft structure | distance of the aperture centres (front face of the radar panels of the 3D model) to the ship axis at z = 0 (was 4.926 m) |
| `block_mask_db` | 3 | dB | V | 2026-10-22 | `radar/rf/environment.py`: (module load) | The radar: faces and geometry; Environment: spacecraft structure | a position is masked (not scanned) when the structure blocks more than this per pass: blocked fraction f of the aperture tube (near field), loss -20 log(1 - f) per pass (step 2.5, A4) |
| `default_material` | "hull" |  | V | 2026-10-22 | `radar/rf/environment.py`: (module load)<br>`radar/rf/environment.py`: ship_fingerprint | The radar: faces and geometry; Environment: spacecraft structure | material of every triangle of the model outside the material regions (step 2.5, B3) |

Changes of value and of status:

- 2026-10-22 (`9ea4985`) `array_radius_m`: value 4.926 → 5.248
- 2026-10-22 (`9ea4985`) `hull_diameter_m`: value 16.8 → 17.22
- 2026-10-22 (`9ea4985`) `length_m`: value 136.4 → 149.46
- 2026-10-22 (`9ea4985`) `width_m`: value 76.5 → 74.68

## `[ship.material_regions]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `radiator` | {"material": "radiator", "abs_x_min_m": 9.6, "abs_y_max_m": 0.3, "z_min_m": -116.5, "z_max_m": -66.0} | m | V | 2026-10-22 | `radar/rf/environment.py`: _load_regions | The radar: faces and geometry; Environment: spacecraft structure | the radiator wings of the model (plane XZ, tiers from z -66.6 to -115.7 m, tips 30.4 / 37.3 / 29.3 / 21.2 m) beyond the root rails (\|x\| <= 9.53 m); confirmed by the user 2026-10-22 |

No change of value or of status since the entries were added.

## `[ship.materials.hull]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `emissivity` | [0.01, 0.01] | - | V | 2026-10-22 | `radar/rf/environment.py`: _load_materials | The radar: faces and geometry; Environment: spacecraft structure | RF emissivity [S, Ku] of a conductive skin (hull and appendages), optimistic end of 0.001-0.05 (step 2.5, B1) |
| `t_phys_k` | 290 | K | V | 2026-10-22 | `radar/rf/environment.py`: _load_materials | The radar: faces and geometry; Environment: spacecraft structure | physical temperature of the hull and appendages (step 2.5, B2) |

No change of value or of status since the entries were added.

## `[ship.materials.radiator]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `emissivity` | [0.05, 0.05] | - | V | 2026-10-22 | `radar/rf/environment.py`: _load_materials | The radar: faces and geometry; Environment: spacecraft structure | RF emissivity [S, Ku] of the radiator panels, optimistic end of 0.01-0.3 (their high emissivity is in the infrared) (step 2.5, B1) |
| `t_phys_k` | 750 | K | V | 2026-10-22 | `radar/rf/environment.py`: _load_materials | The radar: faces and geometry; Environment: spacecraft structure | radiator temperature, median for a nuclear ship (user, step 2.5, B2) |

No change of value or of status since the entries were added.

## `[sim]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `step_s` | 0.1 | s | V | 2026-10-28 | `truth/scenario.py`: normalise | The tool and its place in the project (scenario simulator) | B2: fixed truth step of the propagation (user, 28 Oct 2026) |
| `pn_n` | 4 | - | V | 2026-10-28 | `truth/propagate.py`: __init__<br>`truth/scenario.py`: normalise<br>`ui/common/scenario_tab.py`: (module load) | The tool and its place in the project (scenario simulator) | C5: navigation constant of the RV terminal guidance (proportional navigation, user, 28 Oct 2026) |
| `ship_manoeuvre_class` | "SHIP" | - | V | 2026-10-29 | `truth/propagate.py`: (module load) | The tool and its place in the project (scenario simulator) | OWNSHIP's manoeuvres (pn, singer): the maximum acceleration of this target class (1 g for SHIP) (user, 29 Oct 2026) |
| `ship_maneuver_tau_s` | 20 | s | V | 2026-10-29 | `truth/propagate.py`: (module load) | The tool and its place in the project (scenario simulator) | OWNSHIP's Singer manoeuvre time constant (user, 29 Oct 2026; the class SHIP has 60 s) |
| `new_body_orbit_radii` | 1.5 | - | V | 2026-10-30 | `truth/scenario.py`: equatorial_orbit | The tool and its place in the project (scenario simulator) | OWNSHIP's circular equatorial orbit when the scenario's central body changes: semi-major axis in equatorial radii of the body (user, 30 Oct 2026) |
| `third_body` | true | - | V | 2026-11-20 | `truth/propagate.py`: (module load) | The tool and its place in the project (scenario simulator) | O4: attraction of the other bodies (Sun and Moon around the Earth, Sun and Earth around the Moon) on the ship and the objects, in every scenario; false only to compare (user, 29 Oct 2026); locked at 5.7 block E (user, 2026-11-20) |
| `planets_gravity` | true | - | V | 2026-11-20 | `truth/propagate.py`: (module load) | The tool and its place in the project (scenario simulator) | the planets (Mercury to Pluto, [sim.planets]) pull the objects too, with the Sun and the Moon or the Earth (differential term, ~1e-10 to 1e-9 m/s2 near the Earth); with sim.third_body only (user, 29 Oct 2026); locked at 5.7 block E (user, 2026-11-20) |
| `moons_gravity` | true | - | V | 2026-11-20 | `truth/propagate.py`: (module load) | The tool and its place in the project (scenario simulator) | the major moons ([sim.moons]) pull the objects too, as the planets, so that scenarios near them stay right (user, 29 Oct 2026: the cost is accepted, +26 % on the lunar scenario, +97 % on charge_1000); with sim.third_body only; locked at 5.7 block E (user, 2026-11-20) |
| `sun_mu_km3_s2` | 1.32712e+11 | km3/s2 | V | 2026-11-20 | `truth/propagate.py`: (module load)<br>`truth/scenario.py`: bodies | The tool and its place in the project (scenario simulator) | O2: heliocentric gravitational constant (IAU 2009 / DE430); locked at 5.7 block E (user, 2026-11-20) |
| `log_step_s` | 1 | s | V | 2026-11-20 | `sim/radar_run.py`: __init__<br>`truth/propagate.py`: (module load)<br>`truth/shared.py`: __init__ | The tool and its place in the project (scenario simulator) | P4: recording interval of the truth (the playback interpolates a cubic on position and velocity; 0.1 s would weigh ~1.7 GB per hour for 1000 objects) (user, 28 Oct 2026); locked at 5.7 block E (user, 2026-11-20) |
| `checkpoint_s` | 10 | s | V | 2026-11-08 | `truth/propagate.py`: (module load) | The tool and its place in the project (scenario simulator) | fork RADARv6_RS, live architecture L2: a full state of the fleet kept at every this of simulated time; an edit restarts the computation from the last one before the instant it touches (user, 8 Nov 2026) |
| `record_chunk_s` | 60 | s | D | 2026-12-15 | — | The tool and its place in the project (scenario simulator) | DW-1 (dynamic world, user 15 December 2026, G3): the truth record allocated for this much play at first, its capacity doubled each time it is full (no capacity fixed in advance) |
| `tai_utc_s` | 37 | s | V | 2026-11-20 | `truth/ephemeris.py`: (module load) | The tool and its place in the project (scenario simulator) | G8: TAI - UTC (leap seconds since 2017); kept constant over the scenarios (future leap seconds unknown); TT = UTC + this + 32.184 s for the ephemerides (user, 29 Oct 2026); locked at 5.7 block E (user, 2026-11-20) |
| `sun_radius_km` | 695700 | km | V | 2026-11-20 | `radar/rf/frames.py`: (module load)<br>`truth/geometry.py`: (module load)<br>`truth/scenario.py`: bodies | The tool and its place in the project (scenario simulator) | G8: nominal solar radius (IAU 2015 B3): apparent disk of the Sun, eclipse of the ship (user, 29 Oct 2026); locked at 5.7 block E (user, 2026-11-20) |
| `sun_j2` | 0 | - | V | 2026-11-20 | `truth/scenario.py`: bodies | The tool and its place in the project (scenario simulator) | the Sun's J2 when it is the central body (user, 30 Oct 2026: none given by the NASA NSSDC fact sheet; ~2e-7, negligible), 0; locked at 5.7 block E (user, 2026-11-20) |
| `sun_rotation` | {"pole_ra_deg": 286.13, "pole_dec_deg": 63.87, "w0_deg": 84.176, "rate_deg_day": 14.1844} | deg, deg, deg, deg/day | V | 2026-11-20 | `truth/scenario.py`: bodies<br>`ui/common/sim_view.py`: (module load) | The tool and its place in the project (scenario simulator) | rotation of the Sun on itself in the 3D views (IAU WGCCRE 2015: pole, prime meridian W = w0 + rate x days from J2000; sidereal period 25.38 days) (user, 29 Oct 2026); locked at 5.7 block E (user, 2026-11-20) |
| `use_numba` | true | - | V | 2026-11-20 | `truth/fast.py`: (module load) | The tool and its place in the project (scenario simulator) | compiled kernels of the propagation and the flown attitudes (truth/fast.py) when numba is installed; false: the numpy code (same results to rounding) (user, 29 Oct 2026: scenarios of 1000+ objects); locked at 5.7 block E (user, 2026-11-20) |
| `parallel_min_rows` | 32 | - | V | 2026-11-20 | `truth/propagate.py`: (module load) | The tool and its place in the project (scenario simulator) | C2: the gravity of the full computation on all the cores (sim/fast.gravity_par, the same result to the bit) from this many active rows, below it on one core (the threads' start costs a few microseconds per call) (user, 8 Nov 2026: 32, the crossover measured on the desktop, one core 9.3 us against 8.8 us at 32 rows); locked at 5.7 block E (user, 2026-11-20) |
| `rcs_trunc_sigmas` | 2 | - | V | 2026-11-20 | `truth/geometry.py`: (module load) | The tool and its place in the project (scenario simulator) | G6: the RCS offset of each object against its class mean (rcs_spread_db, 1 sigma) is drawn once and truncated at this, as tool.robustness.rcs_trunc_sigmas (user, 29 Oct 2026); locked at 5.7 block E (user, 2026-11-20) |
| `nav_pos_sigma_m` | 1 | m | V | 2026-11-20 | `truth/engine.py`: (module load) | The tool and its place in the project (scenario simulator) | N3: ship position knowledge, 1 sigma per axis, a constant offset drawn once per run (orbit restitution varies slowly); only with meta.nav_errors (user, 29 Oct 2026); locked at 5.7 block E (user, 2026-11-20) |
| `nav_vel_sigma_mps` | 0.001 | m/s | V | 2026-11-20 | `truth/engine.py`: (module load) | The tool and its place in the project (scenario simulator) | N3: ship velocity knowledge, 1 sigma per axis, constant offset drawn once per run; only with meta.nav_errors (user, 29 Oct 2026); locked at 5.7 block E (user, 2026-11-20) |
| `galactic` | {"pole_ra_deg": 192.85948, "pole_dec_deg": 27.12825, "centre_ra_deg": 266.4051, "centre_dec_deg": -28.93617} | deg | V | 2026-11-20 | `truth/engine.py`: (module load) | The tool and its place in the project (scenario simulator) | N6: north galactic pole and galactic centre in ICRF (IAU / Hipparcos), turned into the ship frame for the mission sky (user, 29 Oct 2026); locked at 5.7 block E (user, 2026-11-20) |

Changes of value and of status:

- 2026-11-20 (`497de02`) `galactic`: status D → V
- 2026-11-20 (`497de02`) `log_step_s`: status D → V
- 2026-11-20 (`497de02`) `moons_gravity`: status D → V
- 2026-11-20 (`497de02`) `nav_pos_sigma_m`: status D → V
- 2026-11-20 (`497de02`) `nav_vel_sigma_mps`: status D → V
- 2026-11-20 (`497de02`) `parallel_min_rows`: status D → V
- 2026-11-20 (`497de02`) `planets_gravity`: status D → V
- 2026-11-20 (`497de02`) `rcs_trunc_sigmas`: status D → V
- 2026-11-20 (`497de02`) `sun_j2`: status D → V
- 2026-11-20 (`497de02`) `sun_mu_km3_s2`: status D → V
- 2026-11-20 (`497de02`) `sun_radius_km`: status D → V
- 2026-11-20 (`497de02`) `sun_rotation`: status D → V
- 2026-11-20 (`497de02`) `tai_utc_s`: status D → V
- 2026-11-20 (`497de02`) `third_body`: status D → V
- 2026-11-20 (`497de02`) `use_numba`: status D → V

## `[sim.rv_launch]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `eject_speed_mps` | 75 | m/s | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | ejection speed out of the cell along its normal, relative to the ship (NISO and enemy ships, C4-C5) (user, 6 Dec 2026) |
| `ignition_dist_m` | 10 | m | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | main motor ignition when the RV is this far from the ship (user, 6 Dec 2026) |
| `motor_accel_mps2` | 245.166 | m/s2 | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | solid main motor, single burn, constant axial acceleration along the nose (+Z body), 25 g; masses not modelled (user, 6 Dec 2026) |
| `motor_dv_mps` | 3000 | m/s | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | delta-v of the main motor (burn time 3000 / 245.17 = 12.2 s) (user, 6 Dec 2026) |
| `dacs_accel_mps2` | 735.499 | m/s2 | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | divert and attitude control system, lateral acceleration normal to the body axis, 75 g (largest resultant with the motor sqrt(25^2 + 75^2) = 79.06 g, C1) (user, 6 Dec 2026) |
| `dacs_dv_mps` | 1000 | m/s | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | delta-v budget of the DACS, separate from the motor; every lateral acceleration delivered spends it, gravity losses not counted (C6); empty: no more divert (user, 6 Dec 2026) |
| `dacs_reserve_mps` | 700 | m/s | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | part of the DACS budget kept for after the motor's burn-out: during the burn the DACS spends at most dacs_dv_mps - this (C6, option a) (user, 6 Dec 2026) |
| `slew_rate_dps` | 360 | deg/s | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | RV agility, every axis (pitch-over and attitude type thrust) (user, 6 Dec 2026) |
| `slew_accel_dps2` | 360 | deg/s2 | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | RV angular acceleration, every axis (user, 6 Dec 2026) |
| `niso_deck_y_m` | 7.1 | m | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | NISO launch blocks: flat deck at ship y = +this (back, block +Y) and -this (belly, block -Y), cells normal to the deck; measured on LP_NISO.obj, ship frame (user, 6 Dec 2026) |
| `niso_deck_x_min_m` | -4 | m | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | NISO deck width, ship x, lower bound (user, 6 Dec 2026) |
| `niso_deck_x_max_m` | 4 | m | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | NISO deck width, ship x, upper bound (user, 6 Dec 2026) |
| `niso_deck_z_min_m` | -106.7 | m | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | NISO deck length, ship z, aft bound (user, 6 Dec 2026) |
| `niso_deck_z_max_m` | -89.3 | m | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | NISO deck length, ship z, fore bound (the sets are filled from here, fore to aft) (user, 6 Dec 2026) |
| `niso_set_pitch_m` | 2.2 | m | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | pitch of the sets along z (user, 6 Dec 2026) |
| `niso_cell_pitch_m` | 0.9 | m | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | pitch of the cells, x and z (user, 6 Dec 2026) |
| `niso_sets_across` | 2 | - | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | sets across the deck (x) per block; the gap between them follows from the deck width (user, 6 Dec 2026) |
| `niso_sets_along` | 8 | - | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | sets along the deck (z) per block; 16 sets, 128 cells per block, 256 on the ship (user, 6 Dec 2026) |
| `niso_cells_across` | 4 | - | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | cells across (x) per set (user, 6 Dec 2026) |
| `niso_cells_along` | 2 | - | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | cells along (z) per set (user, 6 Dec 2026) |
| `set_interval_s` | 0.5 | s | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | one shot every this per set; the sets of a block fire in parallel (NISO and enemy ships) (user, 6 Dec 2026) |
| `enemy_launch_radius_m` | 10 | m | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | enemy ship: single launch point this far from the hull axis, at mid-length, on the side facing the target (game value) (user, 6 Dec 2026) |
| `thrust_min_mps2` | 0.1 | m/s2 | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | attitude type thrust of the standalone RVs (step D1, Q4): below this commanded acceleration (PN, burn, Singer) the RV is off thrust, its seeker on its target (none: attitude held) (user, 6 Dec 2026) |
| `dispersion` | true | - | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | launch dispersion of every launched RV (NISO's and the enemy ships'), drawn once per RV from the scenario seed and its id: without it the RVs of one enemy salvo fly exactly the same path (user, 6 Dec 2026, option a in five steps); false: the perfect flight (tests) |
| `eject_speed_sigma_mps` | 1 | m/s | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | dispersion step 1: standard deviation of the ejection speed out of the cell, around eject_speed_mps (user, 6 Dec 2026) |
| `eject_dir_sigma_deg` | 2 | deg | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | dispersion step 2: standard deviation of the ejection direction about the cell normal, per axis normal to it (tip-off: the velocity and the nose leave along the drawn direction) (user, 6 Dec 2026) |
| `ignition_sigma_s` | 0.05 | s | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | dispersion step 3: standard deviation of the main motor's ignition delay around ignition_delay_s (ignition_dist_m / eject_speed_mps), kept at least 10 % of it (user, 6 Dec 2026) |
| `motor_accel_sigma_pct` | 1 | % | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | dispersion step 4: standard deviation of the main motor acceleration around motor_accel_mps2, in percent, not clipped (3 sigma below 100 %); the delta-v motor_dv_mps stays fixed, the burn time = dv / accel per RV (user, 6 Dec 2026) |
| `turn_step_s` | 0.01 | s | V | 2026-12-06 | `truth/rv_launch.py`: load | The tool and its place in the project (scenario simulator) | truth sub-step while a launched RV under thrust is still turning (pitch-over): the nose may turn 36 deg in a 0.1 s step (user, 6 Dec 2026) |
| `prep_delay_s` | 1 | s | D | 2026-12-16 | — | The tool and its place in the project (scenario simulator) | an ownship launch authorised leaves this long after (the RVs' preparation; its cells shown in preparation meanwhile): user 16 Dec 2026, P1-P8 accepted; a scripted launch's t_s is its departure, prepared from t_s - this |

No change of value or of status since the entries were added.

## `[sim.stream]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `lead_s` | 10 | s | D | 2026-12-14 | `sim/radar_run.py`: __init__<br>`truth/stream.py`: __init__ | The tool and its place in the project (scenario simulator) | RTT-0 V1: target lead of the truth stream (t_avail) over the played instant, simulated seconds: one checkpoint interval; at x100 a tenth of a wall second (user, 14 December 2026) |
| `lead_min_s` | 2 | s | D | 2026-12-14 | `sim/radar_run.py`: __init__<br>`truth/stream.py`: __init__ | The tool and its place in the project (scenario simulator) | RTT-0 V2: below this lead the play clock waits and the Player shows TRUTH LAG (no silent slow-down); above the engine's look-ahead plus one record interval (user, 14 December 2026) |
| `chunk_s` | 1 | s | D | 2026-12-15 | `truth/stream.py`: __init__ | The tool and its place in the project (scenario simulator) | RTT-1: simulated time the stream's worker advances per turn; the geometry and the surfaces table are computed on this block (user, 15 December 2026; to measure at RTT-1 task 4) |
| `idle_ms` | 5 | ms | D | 2026-12-15 | `truth/stream.py`: __init__ | The tool and its place in the project (scenario simulator) | RTT-1: the worker's wait when the lead is reached (no busy loop) (user, 15 December 2026) |
| `lookahead_s` | 600 | s | D | 2026-12-15 | `truth/stream.py`: stream_settings | The tool and its place in the project (scenario simulator) | RTT-0 V5 (accepted 14 December 2026): the display's look-ahead record (PLN TRAJ, closest approach, encounter): a second stream kept this far ahead of the play in the engine process, shared with the display; it knows the scenario's events, not the operator's future actions (RTT-4: run continuously instead of a copy refreshed every lookahead_refresh_s, the same cost; user, 15 December 2026: RTT-2/3/4 autonomously) |
| `display_refresh_ms` | 500 | ms | D | 2026-12-15 | `truth/stream.py`: stream_settings | The tool and its place in the project (scenario simulator) | RTT-4: the display takes the look-ahead record's growth at most this often (wall time; the views of the shared record renewed, the scene kept) (user, 15 December 2026: RTT-2/3/4 autonomously) |
| `in_player` | true | - | D | 2026-12-15 | `truth/stream.py`: stream_settings | The tool and its place in the project (scenario simulator) | RTT-3: the Player's engine process propagates the truth as it plays (no journal of the flight plan needed, the real-time model only, V8); false: the former play on the journal (kept as a fallback during phase RTT) (user, 15 December 2026: RTT-2/3/4 autonomously) |

No change of value or of status since the entries were added.

## `[sim.oracle]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `beam_cone_hpbw` | 3 | HPBW | V | 2026-12-06 | `truth/oracle.py`: (module load) | The tool and its place in the project (scenario simulator) | O1: a body within this many half-power beam widths of the beam axis gives an echo (main lobe and first side lobes, weighed by the antenna gain in 6.4-3), none beyond (user, 6 Dec 2026) |

No change of value or of status since the entries were added.

## `[sim.rv_pointing]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `jitter` | true | - | V | 2026-12-06 | `truth/rv_pointing.py`: load | The tool and its place in the project (scenario simulator) | the attitude of every RV as read (RCS, el / az, 3D view) oscillates about the perfect aim; false: the perfect aim (tests) (user, 6 Dec 2026) |
| `seeker_sigma_deg` | 0.5 | deg | V | 2026-12-06 | `truth/rv_pointing.py`: load | The tool and its place in the project (scenario simulator) | seeker (AD) tracking error and noise, 1 sigma per axis, every axis (pitch, yaw, roll) (user, 6 Dec 2026) |
| `attitude_sigma_deg` | 0.5 | deg | V | 2026-12-06 | `truth/rv_pointing.py`: load | The tool and its place in the project (scenario simulator) | attitude control limit cycle (on-off DACS about a dead band), 1 sigma per axis, every axis; independent of the seeker's (user, 6 Dec 2026) |
| `f_min_hz` | 0.2 | Hz | V | 2026-12-06 | `truth/rv_pointing.py`: load | The tool and its place in the project (scenario simulator) | lowest frequency of the jitter sines (user, 6 Dec 2026) |
| `f_max_hz` | 2 | Hz | V | 2026-12-06 | `truth/rv_pointing.py`: load | The tool and its place in the project (scenario simulator) | highest frequency of the jitter sines (user, 6 Dec 2026) |
| `n_sines` | 3 | - | V | 2026-12-06 | `truth/rv_pointing.py`: load | The tool and its place in the project (scenario simulator) | sines per source and per axis, equal amplitudes sigma x sqrt(2 / n), frequencies uniform in f_min_hz-f_max_hz, phases uniform, drawn once per RV (user, 6 Dec 2026) |

No change of value or of status since the entries were added.

## `[sim.rcs_files]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `RV` | "FR" | - | V | 2026-12-06 | `truth/rcs_truth.py`: class_files | The tool and its place in the project (scenario simulator) | F-6: default RCS file of the class RV, the FR model of the SER calculator (user, 6 Dec 2026); an object picks another with its rcs_file, or 'none' for the class model |

No change of value or of status since the entries were added.

## `[sim.bodies]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `earth` | {"mu_km3_s2": 398600.4418, "j2": 0.00108262668, "r_eq_km": 6378.137, "radius_km": 6371.0, "pole_ra_deg": 0.0, "pole_dec_deg": 90.0} | km3/s2, -, km, km, deg, deg | V | 2026-10-28 | `truth/scenario.py`: bodies | The tool and its place in the project (scenario simulator) | C1: WGS 84 / EGM 2008 (mu, J2, equatorial radius); mean radius as sky.surface.earth; pole = ICRF Z, precession left out (P2) (user, 28 Oct 2026) |
| `moon` | {"mu_km3_s2": 4902.800066, "j2": 0.0002033, "r_eq_km": 1738.1, "radius_km": 1737.4, "pole_ra_deg": 269.9949, "pole_dec_deg": 66.5392} | km3/s2, -, km, km, deg, deg | V | 2026-10-28 | `truth/scenario.py`: bodies | The tool and its place in the project (scenario simulator) | C1: usual lunar values (GRAIL); mean radius as sky.surface.moon; IAU pole, constant terms (P2) (user, 28 Oct 2026) |

No change of value or of status since the entries were added.

## `[sim.planets]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `mercury` | {"mu_km3_s2": 22031.868551, "j2": 5.03e-05, "r_eq_km": 2440.5, "radius_km": 2439.4, "pole_ra_deg": 281.0103, "pole_dec_deg": 61.4155, "w0_deg": 329.5988, "rate_deg_day": 6.1385108} | km3/s2, -, km, km, deg, deg, deg, deg/day | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/scenario.py`: bodies<br>`truth/scenario.py`: equator_axes<br>`ui/common/sim_view.py`: (module load) | The tool and its place in the project (scenario simulator) | IAU WGCCRE 2015 (Archinal et al. 2018): pole and prime meridian W = w0 + rate x days from J2000, constant terms; mean radius; GM of the planet alone (JPL sats/phys_par, read 29 Oct 2026: its moons are bodies of their own, [sim.moons]); J2 and equatorial radius (1 bar for the giants) from the NASA NSSDC fact sheets, read 30 Oct 2026 (Pluto: none given, 0); values from memory of these tables, to be checked (user, 29 Oct 2026) |
| `venus` | {"mu_km3_s2": 324858.592, "j2": 4.458e-06, "r_eq_km": 6051.8, "radius_km": 6051.8, "pole_ra_deg": 272.76, "pole_dec_deg": 67.16, "w0_deg": 160.2, "rate_deg_day": -1.4813688} | km3/s2, -, km, km, deg, deg, deg, deg/day | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/scenario.py`: bodies<br>`truth/scenario.py`: equator_axes<br>`ui/common/sim_view.py`: (module load) | The tool and its place in the project (scenario simulator) | IAU WGCCRE 2015 (Archinal et al. 2018): pole and prime meridian W = w0 + rate x days from J2000, constant terms; mean radius; GM of the planet alone (JPL sats/phys_par, read 29 Oct 2026: its moons are bodies of their own, [sim.moons]); J2 and equatorial radius (1 bar for the giants) from the NASA NSSDC fact sheets, read 30 Oct 2026 (Pluto: none given, 0); values from memory of these tables, to be checked (user, 29 Oct 2026) |
| `mars` | {"mu_km3_s2": 42828.37362, "j2": 0.00196045, "r_eq_km": 3396.2, "radius_km": 3389.5, "pole_ra_deg": 317.269202, "pole_dec_deg": 54.432516, "w0_deg": 176.049863, "rate_deg_day": 350.891982443297} | km3/s2, -, km, km, deg, deg, deg, deg/day | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/scenario.py`: bodies<br>`truth/scenario.py`: equator_axes<br>`ui/common/sim_view.py`: (module load) | The tool and its place in the project (scenario simulator) | IAU WGCCRE 2015 (Archinal et al. 2018): pole and prime meridian W = w0 + rate x days from J2000, constant terms; mean radius; GM of the planet alone (JPL sats/phys_par, read 29 Oct 2026: its moons are bodies of their own, [sim.moons]); J2 and equatorial radius (1 bar for the giants) from the NASA NSSDC fact sheets, read 30 Oct 2026 (Pluto: none given, 0); values from memory of these tables, to be checked (user, 29 Oct 2026) |
| `jupiter` | {"mu_km3_s2": 126686531.9, "j2": 0.014736, "r_eq_km": 71492.0, "radius_km": 69911.0, "pole_ra_deg": 268.056595, "pole_dec_deg": 64.495303, "w0_deg": 284.95, "rate_deg_day": 870.536} | km3/s2, -, km, km, deg, deg, deg, deg/day | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: _precession<br>`truth/scenario.py`: bodies<br>`truth/scenario.py`: equator_axes<br>`ui/common/sim_view.py`: (module load) | The tool and its place in the project (scenario simulator) | IAU WGCCRE 2015 (Archinal et al. 2018): pole and prime meridian W = w0 + rate x days from J2000, constant terms; mean radius; GM of the planet alone (JPL sats/phys_par, read 29 Oct 2026: its moons are bodies of their own, [sim.moons]); J2 and equatorial radius (1 bar for the giants) from the NASA NSSDC fact sheets, read 30 Oct 2026 (Pluto: none given, 0); values from memory of these tables, to be checked (user, 29 Oct 2026) |
| `saturn` | {"mu_km3_s2": 37931206.23, "j2": 0.016298, "r_eq_km": 60268.0, "radius_km": 58232.0, "pole_ra_deg": 40.589, "pole_dec_deg": 83.537, "w0_deg": 38.9, "rate_deg_day": 810.7939024} | km3/s2, -, km, km, deg, deg, deg, deg/day | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/scenario.py`: bodies<br>`truth/scenario.py`: equator_axes<br>`ui/common/sim_view.py`: (module load) | The tool and its place in the project (scenario simulator) | IAU WGCCRE 2015 (Archinal et al. 2018): pole and prime meridian W = w0 + rate x days from J2000, constant terms; mean radius; GM of the planet alone (JPL sats/phys_par, read 29 Oct 2026: its moons are bodies of their own, [sim.moons]); J2 and equatorial radius (1 bar for the giants) from the NASA NSSDC fact sheets, read 30 Oct 2026 (Pluto: none given, 0); values from memory of these tables, to be checked (user, 29 Oct 2026) |
| `uranus` | {"mu_km3_s2": 5793951.3, "j2": 0.00334343, "r_eq_km": 25559.0, "radius_km": 25362.0, "pole_ra_deg": 257.311, "pole_dec_deg": -15.175, "w0_deg": 203.81, "rate_deg_day": -501.1600928} | km3/s2, -, km, km, deg, deg, deg, deg/day | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: satellite_planetocentric_km<br>`truth/scenario.py`: bodies<br>`truth/scenario.py`: equator_axes<br>`ui/common/sim_view.py`: (module load) | The tool and its place in the project (scenario simulator) | IAU WGCCRE 2015 (Archinal et al. 2018): pole and prime meridian W = w0 + rate x days from J2000, constant terms; mean radius; GM of the planet alone (JPL sats/phys_par, read 29 Oct 2026: its moons are bodies of their own, [sim.moons]); J2 and equatorial radius (1 bar for the giants) from the NASA NSSDC fact sheets, read 30 Oct 2026 (Pluto: none given, 0); values from memory of these tables, to be checked (user, 29 Oct 2026) |
| `neptune` | {"mu_km3_s2": 6835099.97, "j2": 0.003411, "r_eq_km": 24764.0, "radius_km": 24622.0, "pole_ra_deg": 299.36, "pole_dec_deg": 43.46, "w0_deg": 249.978, "rate_deg_day": 541.1397757} | km3/s2, -, km, km, deg, deg, deg, deg/day | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: satellite_planetocentric_km<br>`truth/scenario.py`: bodies<br>`truth/scenario.py`: equator_axes<br>`ui/common/sim_view.py`: (module load) | The tool and its place in the project (scenario simulator) | IAU WGCCRE 2015 (Archinal et al. 2018): pole and prime meridian W = w0 + rate x days from J2000, constant terms; mean radius; GM of the planet alone (JPL sats/phys_par, read 29 Oct 2026: its moons are bodies of their own, [sim.moons]); J2 and equatorial radius (1 bar for the giants) from the NASA NSSDC fact sheets, read 30 Oct 2026 (Pluto: none given, 0); values from memory of these tables, to be checked (user, 29 Oct 2026) |
| `pluto` | {"mu_km3_s2": 869.3, "j2": 0.0, "r_eq_km": 1188.0, "radius_km": 1188.3, "pole_ra_deg": 132.993, "pole_dec_deg": -6.163, "w0_deg": 302.695, "rate_deg_day": 56.3625225} | km3/s2, -, km, km, deg, deg, deg, deg/day | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: satellite_planetocentric_km<br>`truth/scenario.py`: bodies<br>`truth/scenario.py`: equator_axes<br>`ui/common/sim_view.py`: (module load) | The tool and its place in the project (scenario simulator) | IAU WGCCRE 2015 (Archinal et al. 2018): pole and prime meridian W = w0 + rate x days from J2000, constant terms; mean radius; GM of the planet alone (JPL sats/phys_par, read 29 Oct 2026: its moons are bodies of their own, [sim.moons]); J2 and equatorial radius (1 bar for the giants) from the NASA NSSDC fact sheets, read 30 Oct 2026 (Pluto: none given, 0); values from memory of these tables, to be checked (user, 29 Oct 2026) |

Changes of value and of status:

- 2026-10-29 (`c0a0583`) `jupiter`: value {"mu_km3_s2": 126712764.8, "radius_km": 69911.0, "pole_ra_deg": 268.056595, "pole_dec_deg": 64.495303, "w0_deg": 284.95, "rate_deg_day": 870.536} → {"mu_km3_s2": 126686531.9, "radius_km": 69911.0, "pole_ra_deg": 268.056595, "pole_dec_deg": 64.495303, "w0_deg": 284.95, "rate_deg_day": 870.536}
- 2026-10-29 (`c0a0583`) `mars`: value {"mu_km3_s2": 42828.375214, "radius_km": 3389.5, "pole_ra_deg": 317.269202, "pole_dec_deg": 54.432516, "w0_deg": 176.049863, "rate_deg_day": 350.891982443297} → {"mu_km3_s2": 42828.37362, "radius_km": 3389.5, "pole_ra_deg": 317.269202, "pole_dec_deg": 54.432516, "w0_deg": 176.049863, "rate_deg_day": 350.891982443297}
- 2026-10-29 (`c0a0583`) `neptune`: value {"mu_km3_s2": 6836527.1, "radius_km": 24622.0, "pole_ra_deg": 299.36, "pole_dec_deg": 43.46, "w0_deg": 249.978, "rate_deg_day": 541.1397757} → {"mu_km3_s2": 6835099.97, "radius_km": 24622.0, "pole_ra_deg": 299.36, "pole_dec_deg": 43.46, "w0_deg": 249.978, "rate_deg_day": 541.1397757}
- 2026-10-29 (`c0a0583`) `pluto`: value {"mu_km3_s2": 975.5, "radius_km": 1188.3, "pole_ra_deg": 132.993, "pole_dec_deg": -6.163, "w0_deg": 302.695, "rate_deg_day": 56.3625225} → {"mu_km3_s2": 869.3, "radius_km": 1188.3, "pole_ra_deg": 132.993, "pole_dec_deg": -6.163, "w0_deg": 302.695, "rate_deg_day": 56.3625225}
- 2026-10-29 (`c0a0583`) `saturn`: value {"mu_km3_s2": 37940585.2, "radius_km": 58232.0, "pole_ra_deg": 40.589, "pole_dec_deg": 83.537, "w0_deg": 38.9, "rate_deg_day": 810.7939024} → {"mu_km3_s2": 37931206.23, "radius_km": 58232.0, "pole_ra_deg": 40.589, "pole_dec_deg": 83.537, "w0_deg": 38.9, "rate_deg_day": 810.7939024}
- 2026-10-29 (`c0a0583`) `uranus`: value {"mu_km3_s2": 5794556.4, "radius_km": 25362.0, "pole_ra_deg": 257.311, "pole_dec_deg": -15.175, "w0_deg": 203.81, "rate_deg_day": -501.1600928} → {"mu_km3_s2": 5793951.3, "radius_km": 25362.0, "pole_ra_deg": 257.311, "pole_dec_deg": -15.175, "w0_deg": 203.81, "rate_deg_day": -501.1600928}
- 2026-10-30 (`11330b9`) `jupiter`: value {"mu_km3_s2": 126686531.9, "radius_km": 69911.0, "pole_ra_deg": 268.056595, "pole_dec_deg": 64.495303, "w0_deg": 284.95, "rate_deg_day": 870.536} → {"mu_km3_s2": 126686531.9, "j2": 0.014736, "r_eq_km": 71492.0, "radius_km": 69911.0, "pole_ra_deg": 268.056595, "pole_dec_deg": 64.495303, "w0_deg": 284.95, "rate_deg_day": 870.536}
- 2026-10-30 (`11330b9`) `mars`: value {"mu_km3_s2": 42828.37362, "radius_km": 3389.5, "pole_ra_deg": 317.269202, "pole_dec_deg": 54.432516, "w0_deg": 176.049863, "rate_deg_day": 350.891982443297} → {"mu_km3_s2": 42828.37362, "j2": 0.00196045, "r_eq_km": 3396.2, "radius_km": 3389.5, "pole_ra_deg": 317.269202, "pole_dec_deg": 54.432516, "w0_deg": 176.049863, "rate_deg_day": 350.891982443297}
- 2026-10-30 (`11330b9`) `mercury`: value {"mu_km3_s2": 22031.868551, "radius_km": 2439.4, "pole_ra_deg": 281.0103, "pole_dec_deg": 61.4155, "w0_deg": 329.5988, "rate_deg_day": 6.1385108} → {"mu_km3_s2": 22031.868551, "j2": 5.03e-05, "r_eq_km": 2440.5, "radius_km": 2439.4, "pole_ra_deg": 281.0103, "pole_dec_deg": 61.4155, "w0_deg": 329.5988, "rate_deg_day": 6.1385108}
- 2026-10-30 (`11330b9`) `neptune`: value {"mu_km3_s2": 6835099.97, "radius_km": 24622.0, "pole_ra_deg": 299.36, "pole_dec_deg": 43.46, "w0_deg": 249.978, "rate_deg_day": 541.1397757} → {"mu_km3_s2": 6835099.97, "j2": 0.003411, "r_eq_km": 24764.0, "radius_km": 24622.0, "pole_ra_deg": 299.36, "pole_dec_deg": 43.46, "w0_deg": 249.978, "rate_deg_day": 541.1397757}
- 2026-10-30 (`11330b9`) `pluto`: value {"mu_km3_s2": 869.3, "radius_km": 1188.3, "pole_ra_deg": 132.993, "pole_dec_deg": -6.163, "w0_deg": 302.695, "rate_deg_day": 56.3625225} → {"mu_km3_s2": 869.3, "j2": 0.0, "r_eq_km": 1188.0, "radius_km": 1188.3, "pole_ra_deg": 132.993, "pole_dec_deg": -6.163, "w0_deg": 302.695, "rate_deg_day": 56.3625225}
- 2026-10-30 (`11330b9`) `saturn`: value {"mu_km3_s2": 37931206.23, "radius_km": 58232.0, "pole_ra_deg": 40.589, "pole_dec_deg": 83.537, "w0_deg": 38.9, "rate_deg_day": 810.7939024} → {"mu_km3_s2": 37931206.23, "j2": 0.016298, "r_eq_km": 60268.0, "radius_km": 58232.0, "pole_ra_deg": 40.589, "pole_dec_deg": 83.537, "w0_deg": 38.9, "rate_deg_day": 810.7939024}
- 2026-10-30 (`11330b9`) `uranus`: value {"mu_km3_s2": 5793951.3, "radius_km": 25362.0, "pole_ra_deg": 257.311, "pole_dec_deg": -15.175, "w0_deg": 203.81, "rate_deg_day": -501.1600928} → {"mu_km3_s2": 5793951.3, "j2": 0.00334343, "r_eq_km": 25559.0, "radius_km": 25362.0, "pole_ra_deg": 257.311, "pole_dec_deg": -15.175, "w0_deg": 203.81, "rate_deg_day": -501.1600928}
- 2026-10-30 (`11330b9`) `venus`: value {"mu_km3_s2": 324858.592, "radius_km": 6051.8, "pole_ra_deg": 272.76, "pole_dec_deg": 67.16, "w0_deg": 160.2, "rate_deg_day": -1.4813688} → {"mu_km3_s2": 324858.592, "j2": 4.458e-06, "r_eq_km": 6051.8, "radius_km": 6051.8, "pole_ra_deg": 272.76, "pole_dec_deg": 67.16, "w0_deg": 160.2, "rate_deg_day": -1.4813688}

## `[sim.moons]`

| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |
|---|---|---|---|---|---|---|---|
| `phobos` | {"planet": "mars", "frame": "laplace", "epoch_d": 0.0, "a_km": 9375.0, "e": 0.015, "w_deg": 216.3, "m_deg": 189.7, "i_deg": 1.1, "node_deg": 169.2, "period_d": 0.318910154, "p_apsis_y": 1.1, "p_node_y": 2.3, "pole_ra_deg": 317.7, "pole_dec_deg": 52.9, "mu_km3_s2": 0.0007087, "radius_km": 11.08} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | period from the IAU synchronous rotation rate 1128.844585 deg/day (WGCCRE 2015; the table gives 0.3187 d, too few digits for 2050); JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `deimos` | {"planet": "mars", "frame": "laplace", "epoch_d": 0.0, "a_km": 23457.0, "e": 0.0, "w_deg": 0.0, "m_deg": 205.0, "i_deg": 1.8, "node_deg": 54.3, "period_d": 1.262440753, "p_apsis_y": 0.0, "p_node_y": 56.2, "pole_ra_deg": 316.6, "pole_dec_deg": 53.5, "mu_km3_s2": 9.62e-05, "radius_km": 6.2} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | period from the IAU synchronous rotation rate 285.161897 deg/day (WGCCRE 2015; the table gives 1.2625 d, too few digits for 2050); JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `io` | {"planet": "jupiter", "frame": "laplace", "epoch_d": 0.0, "a_km": 421800.0, "e": 0.004, "w_deg": 49.1, "m_deg": 330.9, "i_deg": 0.0, "node_deg": 0.0, "period_d": 1.762732, "p_apsis_y": 1.333, "p_node_y": 0.0, "pole_ra_deg": 268.1, "pole_dec_deg": 64.5, "mu_km3_s2": 5959.91547, "radius_km": 1821.49} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `europa` | {"planet": "jupiter", "frame": "laplace", "epoch_d": 0.0, "a_km": 671100.0, "e": 0.009, "w_deg": 45.0, "m_deg": 345.4, "i_deg": 0.5, "node_deg": 184.0, "period_d": 3.525463, "p_apsis_y": 1.394, "p_node_y": 30.202, "pole_ra_deg": 268.1, "pole_dec_deg": 64.5, "mu_km3_s2": 3202.7121, "radius_km": 1560.8} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `ganymede` | {"planet": "jupiter", "frame": "laplace", "epoch_d": 0.0, "a_km": 1070400.0, "e": 0.001, "w_deg": 198.3, "m_deg": 324.8, "i_deg": 0.2, "node_deg": 58.5, "period_d": 7.155588, "p_apsis_y": 68.301, "p_node_y": 137.812, "pole_ra_deg": 268.2, "pole_dec_deg": 64.6, "mu_km3_s2": 9887.83275, "radius_km": 2631.2} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `callisto` | {"planet": "jupiter", "frame": "laplace", "epoch_d": 0.0, "a_km": 1882700.0, "e": 0.007, "w_deg": 43.8, "m_deg": 87.4, "i_deg": 0.3, "node_deg": 309.1, "period_d": 16.69044, "p_apsis_y": 277.921, "p_node_y": 577.264, "pole_ra_deg": 268.7, "pole_dec_deg": 64.8, "mu_km3_s2": 7179.2834, "radius_km": 2410.3} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `amalthea` | {"planet": "jupiter", "frame": "laplace", "epoch_d": 0.0, "a_km": 181400.0, "e": 0.003, "w_deg": 180.1, "m_deg": 310.6, "i_deg": 0.4, "node_deg": 282.9, "period_d": 0.499918, "p_apsis_y": 0.196, "p_node_y": 0.393, "pole_ra_deg": 268.1, "pole_dec_deg": 64.5, "mu_km3_s2": 0.16456, "radius_km": 83.5} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `thebe` | {"planet": "jupiter", "frame": "laplace", "epoch_d": 0.0, "a_km": 221900.0, "e": 0.018, "w_deg": 26.6, "m_deg": 182.1, "i_deg": 1.1, "node_deg": 340.4, "period_d": 0.676105, "p_apsis_y": 0.398, "p_node_y": 0.797, "pole_ra_deg": 268.1, "pole_dec_deg": 64.5, "mu_km3_s2": 0.03015, "radius_km": 49.3} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `himalia` | {"planet": "jupiter", "frame": "ecliptic", "epoch_d": 0.0, "a_km": 11439000.0, "e": 0.16, "w_deg": 321.1, "m_deg": 78.3, "i_deg": 28.4, "node_deg": 64.2, "period_d": 249.909, "p_apsis_y": 187.4, "p_node_y": 297.1, "mu_km3_s2": 0.15155, "radius_km": 85.0} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `metis` | {"planet": "jupiter", "frame": "laplace", "epoch_d": 0.0, "a_km": 128000.0, "e": 0.0, "w_deg": 0.0, "m_deg": 166.0, "i_deg": 0.0, "node_deg": 0.0, "period_d": 0.294779, "p_apsis_y": 0.0, "p_node_y": 0.0, "pole_ra_deg": 268.1, "pole_dec_deg": 64.5, "mu_km3_s2": 0.0025, "radius_km": 21.5} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `mimas` | {"planet": "saturn", "frame": "laplace", "epoch_d": 0.0, "a_km": 186000.0, "e": 0.02, "w_deg": 160.4, "m_deg": 275.3, "i_deg": 1.6, "node_deg": 66.2, "period_d": 0.942422, "p_apsis_y": 0.493, "p_node_y": 0.986, "pole_ra_deg": 40.6, "pole_dec_deg": 83.5, "mu_km3_s2": 2.50349, "radius_km": 198.2} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `enceladus` | {"planet": "saturn", "frame": "laplace", "epoch_d": 0.0, "a_km": 238400.0, "e": 0.005, "w_deg": 119.5, "m_deg": 57.0, "i_deg": 0.0, "node_deg": 0.0, "period_d": 1.370218, "p_apsis_y": 2.916, "p_node_y": 0.0, "pole_ra_deg": 40.6, "pole_dec_deg": 83.5, "mu_km3_s2": 7.21037, "radius_km": 252.1} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `tethys` | {"planet": "saturn", "frame": "laplace", "epoch_d": 0.0, "a_km": 295000.0, "e": 0.001, "w_deg": 335.3, "m_deg": 0.0, "i_deg": 1.1, "node_deg": 273.0, "period_d": 1.887802, "p_apsis_y": 0.005, "p_node_y": 4.982, "pole_ra_deg": 40.6, "pole_dec_deg": 83.5, "mu_km3_s2": 41.21353, "radius_km": 531.1} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `dione` | {"planet": "saturn", "frame": "laplace", "epoch_d": 0.0, "a_km": 377700.0, "e": 0.002, "w_deg": 116.0, "m_deg": 212.0, "i_deg": 0.0, "node_deg": 0.0, "period_d": 2.736916, "p_apsis_y": 11.698, "p_node_y": 0.0, "pole_ra_deg": 40.6, "pole_dec_deg": 83.5, "mu_km3_s2": 73.11607, "radius_km": 561.4} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `rhea` | {"planet": "saturn", "frame": "laplace", "epoch_d": 0.0, "a_km": 527200.0, "e": 0.001, "w_deg": 44.3, "m_deg": 31.5, "i_deg": 0.3, "node_deg": 133.7, "period_d": 4.517503, "p_apsis_y": 33.939, "p_node_y": 35.775, "pole_ra_deg": 40.6, "pole_dec_deg": 83.5, "mu_km3_s2": 153.94175, "radius_km": 763.5} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `titan` | {"planet": "saturn", "frame": "laplace", "epoch_d": 0.0, "a_km": 1221900.0, "e": 0.029, "w_deg": 78.3, "m_deg": 11.7, "i_deg": 0.3, "node_deg": 78.6, "period_d": 15.945448, "p_apsis_y": 346.68, "p_node_y": 687.37, "pole_ra_deg": 36.4, "pole_dec_deg": 84.0, "mu_km3_s2": 8978.1371, "radius_km": 2574.76} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `hyperion` | {"planet": "saturn", "frame": "laplace", "epoch_d": 0.0, "a_km": 1481500.0, "e": 0.105, "w_deg": 214.0, "m_deg": 122.9, "i_deg": 0.6, "node_deg": 87.1, "period_d": 21.276658, "p_apsis_y": 20.843, "p_node_y": 257.625, "pole_ra_deg": 40.2, "pole_dec_deg": 83.6, "mu_km3_s2": 0.37049, "radius_km": 135.0} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `iapetus` | {"planet": "saturn", "frame": "laplace", "epoch_d": 0.0, "a_km": 3561700.0, "e": 0.028, "w_deg": 254.5, "m_deg": 74.8, "i_deg": 7.6, "node_deg": 86.5, "period_d": 79.331002, "p_apsis_y": 1662.9, "p_node_y": 3130.302, "pole_ra_deg": 288.7, "pole_dec_deg": 78.9, "mu_km3_s2": 120.51511, "radius_km": 734.3} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `phoebe` | {"planet": "saturn", "frame": "laplace", "epoch_d": 0.0, "a_km": 12929400.0, "e": 0.164, "w_deg": 240.3, "m_deg": 308.0, "i_deg": 175.2, "node_deg": 192.7, "period_d": 550.30391, "p_apsis_y": 468.321, "p_node_y": 741.483, "pole_ra_deg": 276.0, "pole_dec_deg": 67.5, "mu_km3_s2": 0.55479, "radius_km": 106.5} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `janus` | {"planet": "saturn", "frame": "laplace", "epoch_d": 0.0, "a_km": 151500.0, "e": 0.007, "w_deg": 11.1, "m_deg": 111.7, "i_deg": 0.2, "node_deg": 159.9, "period_d": 0.697353, "p_apsis_y": 0.24, "p_node_y": 0.482, "pole_ra_deg": 40.6, "pole_dec_deg": 83.5, "mu_km3_s2": 0.12662, "radius_km": 89.2} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `epimetheus` | {"planet": "saturn", "frame": "laplace", "epoch_d": 0.0, "a_km": 151400.0, "e": 0.02, "w_deg": 96.3, "m_deg": 197.2, "i_deg": 0.3, "node_deg": 189.8, "period_d": 0.697012, "p_apsis_y": 0.24, "p_node_y": 0.482, "pole_ra_deg": 40.6, "pole_dec_deg": 83.5, "mu_km3_s2": 0.03514, "radius_km": 58.2} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `prometheus` | {"planet": "saturn", "frame": "laplace", "epoch_d": 0.0, "a_km": 139400.0, "e": 0.002, "w_deg": 341.9, "m_deg": 135.4, "i_deg": 0.0, "node_deg": 0.0, "period_d": 0.615878, "p_apsis_y": 0.357, "p_node_y": 0.0, "pole_ra_deg": 40.6, "pole_dec_deg": 83.5, "mu_km3_s2": 0.01071, "radius_km": 43.1} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `pandora` | {"planet": "saturn", "frame": "laplace", "epoch_d": 0.0, "a_km": 141700.0, "e": 0.004, "w_deg": 217.9, "m_deg": 123.9, "i_deg": 0.0, "node_deg": 0.0, "period_d": 0.631369, "p_apsis_y": 0.379, "p_node_y": 0.0, "pole_ra_deg": 40.6, "pole_dec_deg": 83.5, "mu_km3_s2": 0.00926, "radius_km": 40.6} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `helene` | {"planet": "saturn", "frame": "laplace", "epoch_d": 0.0, "a_km": 377600.0, "e": 0.007, "w_deg": 194.3, "m_deg": -64.5, "i_deg": 0.2, "node_deg": 260.8, "period_d": 2.736916, "p_apsis_y": 5.825, "p_node_y": 11.707, "pole_ra_deg": 40.6, "pole_dec_deg": 83.5, "mu_km3_s2": 0.00048, "radius_km": 18.0} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `atlas` | {"planet": "saturn", "frame": "laplace", "epoch_d": 0.0, "a_km": 137700.0, "e": 0.001, "w_deg": 82.3, "m_deg": 289.1, "i_deg": 0.0, "node_deg": 0.0, "period_d": 0.604602, "p_apsis_y": 0.342, "p_node_y": 0.0, "pole_ra_deg": 40.6, "pole_dec_deg": 83.5, "mu_km3_s2": 0.00037, "radius_km": 15.1} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `ariel` | {"planet": "uranus", "frame": "equatorial", "epoch_d": 0.0, "a_km": 190929.0, "e": 0.001, "w_deg": 9.6, "m_deg": 193.5, "i_deg": 0.0, "node_deg": 0.0, "period_d": 2.520379, "p_apsis_y": 28.901, "p_node_y": 0.0, "mu_km3_s2": 83.5, "radius_km": 578.9} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `umbriel` | {"planet": "uranus", "frame": "equatorial", "epoch_d": 0.0, "a_km": 265986.0, "e": 0.004, "w_deg": 183.4, "m_deg": 253.0, "i_deg": 0.1, "node_deg": 174.8, "period_d": 4.144177, "p_apsis_y": 64.126, "p_node_y": 129.945, "mu_km3_s2": 85.1, "radius_km": 584.7} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `titania` | {"planet": "uranus", "frame": "equatorial", "epoch_d": 0.0, "a_km": 436298.0, "e": 0.002, "w_deg": 184.0, "m_deg": 68.1, "i_deg": 0.1, "node_deg": 29.5, "period_d": 8.705869, "p_apsis_y": 579.928, "p_node_y": 1644.649, "mu_km3_s2": 226.9, "radius_km": 788.9} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `oberon` | {"planet": "uranus", "frame": "equatorial", "epoch_d": 0.0, "a_km": 583511.0, "e": 0.002, "w_deg": 132.2, "m_deg": 143.6, "i_deg": 0.1, "node_deg": 76.8, "period_d": 13.463237, "p_apsis_y": 158.604, "p_node_y": 192.798, "mu_km3_s2": 205.3, "radius_km": 761.4} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `miranda` | {"planet": "uranus", "frame": "equatorial", "epoch_d": 0.0, "a_km": 129846.0, "e": 0.001, "w_deg": 154.8, "m_deg": 73.0, "i_deg": 4.4, "node_deg": 100.9, "period_d": 1.413479, "p_apsis_y": 8.939, "p_node_y": 17.787, "mu_km3_s2": 4.3, "radius_km": 235.8} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `triton` | {"planet": "neptune", "frame": "equatorial", "epoch_d": 0.0, "a_km": 354800.0, "e": 0.0, "w_deg": 0.0, "m_deg": 63.0, "i_deg": 157.3, "node_deg": 177.7, "period_d": 5.876854078, "p_apsis_y": 675.2, "p_node_y": 299.4, "mu_km3_s2": 1428.49546, "radius_km": 1352.6} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | period from the IAU synchronous rotation rate 61.2572637 deg/day (WGCCRE 2015; the table gives 5.8792 d, too few digits for 2050); JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `nereid` | {"planet": "neptune", "frame": "ecliptic", "epoch_d": 7304.5, "a_km": 5513900.0, "e": 0.751, "w_deg": 296.8, "m_deg": 318.5, "i_deg": 5.1, "node_deg": 319.5, "period_d": 360.133039, "p_apsis_y": 7990.433, "p_node_y": 9426.334, "mu_km3_s2": 1.7, "radius_km": 170.0} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-30 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026); mu_km3_s2 is an ESTIMATE, no measured mass: radius 170 km, density 1.0 to 1.5 g/cm3, the middle of 1.4 to 2.1 km3/s2 (user, 2026-10-30) |
| `galatea` | {"planet": "neptune", "frame": "equatorial", "epoch_d": 0.0, "a_km": 62000.0, "e": 0.001, "w_deg": 113.9, "m_deg": 12.0, "i_deg": 0.0, "node_deg": 0.0, "period_d": 0.4292, "p_apsis_y": 1.4, "p_node_y": 299.4, "mu_km3_s2": 0.1899, "radius_km": 79.0} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `larissa` | {"planet": "neptune", "frame": "equatorial", "epoch_d": 0.0, "a_km": 73600.0, "e": 0.001, "w_deg": 222.0, "m_deg": 215.1, "i_deg": 0.2, "node_deg": 317.4, "period_d": 0.5549, "p_apsis_y": 1.3, "p_node_y": 2.5, "mu_km3_s2": 0.25484, "radius_km": 96.0} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `proteus` | {"planet": "neptune", "frame": "equatorial", "epoch_d": 0.0, "a_km": 117700.0, "e": 0.001, "w_deg": 357.2, "m_deg": 297.4, "i_deg": 0.6, "node_deg": 355.5, "period_d": 1.1229, "p_apsis_y": 6.5, "p_node_y": 13.1, "mu_km3_s2": 2.58342, "radius_km": 208.0} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `despina` | {"planet": "neptune", "frame": "equatorial", "epoch_d": 0.0, "a_km": 52600.0, "e": 0.001, "w_deg": 182.1, "m_deg": 354.1, "i_deg": 0.0, "node_deg": 0.0, "period_d": 0.3347, "p_apsis_y": 0.8, "p_node_y": 299.4, "mu_km3_s2": 0.11673, "radius_km": 74.0} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `thalassa` | {"planet": "neptune", "frame": "equatorial", "epoch_d": 0.0, "a_km": 50100.0, "e": 0.001, "w_deg": 223.6, "m_deg": 3.0, "i_deg": 0.2, "node_deg": 124.7, "period_d": 0.3118, "p_apsis_y": 0.3, "p_node_y": 0.7, "mu_km3_s2": 0.02359, "radius_km": 40.0} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `naiad` | {"planet": "neptune", "frame": "equatorial", "epoch_d": 0.0, "a_km": 48300.0, "e": 0.001, "w_deg": 144.5, "m_deg": 6.1, "i_deg": 4.7, "node_deg": 38.7, "period_d": 0.2951, "p_apsis_y": 0.3, "p_node_y": 0.6, "mu_km3_s2": 0.00853, "radius_km": 29.0} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `charon` | {"planet": "pluto", "frame": "equatorial", "epoch_d": 0.0, "a_km": 19600.0, "e": 0.0, "w_deg": 0.0, "m_deg": 304.1, "i_deg": 0.0, "node_deg": 0.0, "period_d": 6.387222, "p_apsis_y": 0.0, "p_node_y": 0.0, "mu_km3_s2": 106.1, "radius_km": 606.0} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `nix` | {"planet": "pluto", "frame": "equatorial", "epoch_d": 0.0, "a_km": 49300.0, "e": 0.015, "w_deg": 31.4, "m_deg": 338.2, "i_deg": 0.0, "node_deg": 0.0, "period_d": 24.85, "p_apsis_y": 0.0, "p_node_y": 0.0, "mu_km3_s2": 0.0015, "radius_km": 18.0} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |
| `hydra` | {"planet": "pluto", "frame": "equatorial", "epoch_d": 0.0, "a_km": 65200.0, "e": 0.009, "w_deg": 139.3, "m_deg": 335.0, "i_deg": 0.3, "node_deg": 114.3, "period_d": 38.2, "p_apsis_y": 0.0, "p_node_y": 14.0, "mu_km3_s2": 0.002, "radius_km": 18.5} | -, -, days from J2000 TDB, km, -, deg, deg, deg, deg, days, years, years, deg, deg, km3/s2, km | V | 2026-10-29 | `radar/rf/frames.py`: (module load)<br>`truth/ephemeris.py`: moons | The tool and its place in the project (scenario simulator) | JPL SSD planetary satellite mean elements (ssd.jpl.nasa.gov/sats/elem) and physical parameters (/sats/phys_par), read 29 Oct 2026; mean elements of a precessing ellipse, not an ephemeris: shape and orientation right, the phase drifts with the period's few digits (user, 29 Oct 2026) |

Changes of value and of status:

- 2026-11-08 (`5f96453`) `nereid`: value {"planet": "neptune", "frame": "ecliptic", "epoch_d": 7304.5, "a_km": 5513900.0, "e": 0.751, "w_deg": 296.8, "m_deg": 318.5, "i_deg": 5.1, "node_deg": 319.5, "period_d": 360.133039, "p_apsis_y": 7990.433, "p_node_y": 9426.334, "mu_km3_s2": 0.0, "radius_km": 170.0} → {"planet": "neptune", "frame": "ecliptic", "epoch_d": 7304.5, "a_km": 5513900.0, "e": 0.751, "w_deg": 296.8, "m_deg": 318.5, "i_deg": 5.1, "node_deg": 319.5, "period_d": 360.133039, "p_apsis_y": 7990.433, "p_node_y": 9426.334, "mu_km3_s2": 1.7, "radius_km": 170.0}

## Annex: settings of the tool

| Setting | Value | Unit |
|---|---|---|
| `tool.cli.refresh_s` | 120 |  |
| `tool.cli.frequency_ghz` | 2.8 |  |
| `tool.cli.scan_angle_deg` | 0 |  |
| `tool.cli.target` | "ST" |  |
| `tool.optimizer.freq_step_mhz` | 5 |  |
| `tool.optimizer.freq_coarse_mhz` | 20 |  |
| `tool.optimizer.freq_fine_span_mhz` | 20 |  |
| `tool.optimizer.freq_quiet_centres` | 3 |  |
| `tool.optimizer.spacing_after_frequency` | true |  |
| `tool.optimizer.excluded_flag_frac` | 0.5 |  |
| `tool.optimizer.tie_rel_tol` | 1e-09 |  |
| `tool.optimizer.tau_s` | [5e-06, 1e-05, 2e-05, 5e-05, 0.0001, 0.0002, 0.0004, 0.0006, 0.0008, 0.001, 0.0012, 0.0015, 0.002, 0.003] |  |
| `tool.optimizer.n_pulses` | [1, 2, 3, 4, 6, 8, 12, 16, 24, 32] |  |
| `tool.optimizer.tx_modes` | ["single", "superposition", "partition"] |  |
| `tool.optimizer.sig_bw_mhz` | [10.0, 20.0, 30.0, 50.0, 75.0, 100.0, 150.0, 200.0] |  |
| `tool.optimizer.pri_min_s` | 0.001 |  |
| `tool.optimizer.theta_bin_deg` | 1 |  |
| `tool.optimizer.bin_deg` | 5 |  |
| `tool.optimizer.max_wf_per_sector` | 4 |  |
| `tool.optimizer.short_tol` | 0.01 |  |
| `tool.optimizer.short_rank_band` | 0.05 |  |
| `tool.optimizer.short_struct_min` | 0.05 |  |
| `tool.optimizer.n_alphas` | 21 |  |
| `tool.optimizer.short_penalty` | 1e+06 |  |
| `tool.optimizer.sphere_res_deg` | 0.2 |  |
| `tool.optimizer.solve_cache_size` | 262144 |  |
| `tool.optimizer.solve_base_cache_size` | 16384 |  |
| `tool.optimizer.mask_cache_size` | 64 |  |
| `tool.optimizer.lattice_cache_size` | 4096 |  |
| `tool.optimizer.parallel_min_sectors` | 6 |  |
| `tool.optimizer.max_workers` | 0 |  |
| `tool.global_opt.max_iterations` | 3 |  |
| `tool.global_opt.alternatives` | 6 |  |
| `tool.global_opt.realloc_mode` | "PRIO_SEARCH" |  |
| `tool.global_opt.load_ceiling` | 0.8 |  |
| `tool.global_opt.reuse_corrections` | 2 |  |
| `tool.global_opt.reuse_bisections` | 8 |  |
| `tool.global_opt.rr_min_search_s` | 1 |  |
| `tool.global_opt.sat_stretch_track` | [1.0, 2.0, 4.0, 8.0, 16.0] |  |
| `tool.global_opt.sat_stretch_stage` | 4 |  |
| `tool.global_opt.sat_stretch_search` | [2.0, 4.0, 8.0, 16.0] |  |
| `tool.global_opt.sat_probe_frac` | 0.1 |  |
| `tool.global_opt.rr_min_track_s` | 0.1 |  |
| `tool.global_opt.rho_min` | 0.8 |  |
| `tool.global_opt.alloc_ratio_bin_db` | 0.5 |  |
| `tool.global_opt.confirm_replans` | 4 |  |
| `tool.profile.sample_turn_deg` | 2 |  |
| `tool.profile.sample_max_s` | 60 |  |
| `tool.profile.flag_drop_db` | 0.5 |  |
| `tool.profile.flag_max` | 8 |  |
| `tool.validation.verify_bisections` | 6 |  |
| `tool.montecarlo.seed` | 1 |  |
| `tool.montecarlo.n_min` | 200 |  |
| `tool.montecarlo.n_max` | 5000 |  |
| `tool.montecarlo.ci_tol` | 0.01 |  |
| `tool.montecarlo.ci_level` | 0.95 |  |
| `tool.montecarlo.horizon_max_s` | 600 |  |
| `tool.montecarlo.warmup_revisits` | 2 |  |
| `tool.montecarlo.v_draw` | "max" |  |
| `tool.montecarlo.n_rep` | 10 |  |
| `tool.montecarlo.tracks_per_bracket` | 2000 |  |
| `tool.montecarlo.updates_per_track` | 200 |  |
| `tool.montecarlo.batch` | 200 |  |
| `tool.montecarlo.pd_look_floor` | 1e-05 |  |
| `tool.montecarlo.late_update_max` | 0.01 |  |
| `tool.montecarlo.late_search_frac` | 0.1 |  |
| `tool.montecarlo.late_search_max` | 0.01 |  |
| `tool.montecarlo.ceiling_bisections` | 6 |  |
| `tool.robustness.seed` | 2026 |  |
| `tool.robustness.budget_s` | 1200 |  |
| `tool.robustness.n_targets` | 2000 |  |
| `tool.robustness.tracks_per_bracket` | 500 |  |
| `tool.robustness.n_rep` | 5 |  |
| `tool.robustness.rcs_trunc_sigmas` | 2 |  |
| `tool.robustness.frontal_cone_deg` | 30 |  |
| `tool.robustness.rot_factor` | 3 |  |
| `tool.robustness.fluct_alt_p` | 0.5 |  |
| `tool.robustness.classes` | ["ST", "GENERIC", "RV", "SHIP", "DEBRIS", "DECOY"] |  |
| `tool.robustness.range_km.ST` | [3000, 8000] |  |
| `tool.robustness.range_km.GENERIC` | [500, 3000] |  |
| `tool.robustness.range_km.RV` | [300, 1000] |  |
| `tool.robustness.range_km.SHIP` | [1000, 4000] |  |
| `tool.robustness.range_km.DEBRIS` | [100, 400] |  |
| `tool.robustness.range_km.DECOY` | [300, 1000] |  |
| `tool.robustness.rr_s.ST` | [60, 180] |  |
| `tool.robustness.rr_s.GENERIC` | [20, 60] |  |
| `tool.robustness.rr_s.RV` | [10, 30] |  |
| `tool.robustness.rr_s.SHIP` | [30, 120] |  |
| `tool.robustness.rr_s.DEBRIS` | [10, 60] |  |
| `tool.robustness.rr_s.DECOY` | [10, 30] |  |
| `tool.robustness.track_rr_s.GENERIC` | [2, 4] |  |
| `tool.robustness.track_rr_s.RV` | [0.5, 0.9] |  |
| `tool.robustness.track_rr_s.SHIP` | [2, 4] |  |
| `tool.robustness.v_close_min_frac` | 0.2 |  |
| `tool.robustness.box_az_deg` | [30, 90] |  |
| `tool.robustness.box_el_deg` | [20, 50] |  |
| `tool.robustness.el_span_deg` | [-30, 60] |  |
| `tool.robustness.angle_zone_deg` | [0.3, 0.5] |  |
| `tool.robustness.range_acc_m` | [20, 50] |  |
| `tool.robustness.vr_acc_mps` | [5, 15] |  |
| `tool.robustness.tracks_n` | [2, 5] |  |
| `tool.scheduler.horizon_max_s` | 60 |  |
| `tool.scheduler.seed` | 1 |  |
| `tool.scanorder.n_shifts` | 3 |  |
| `tool.scanorder.coarse_cells` | 5 |  |
| `tool.scanorder.uniformity_fractions` | [0.1, 0.25, 0.5] |  |
| `tool.scanorder.revisit_flag_frac` | 0.1 |  |
| `tool.thermal.junction_check` | false |  |
| `tool.tracking.n_ranges` | 8 |  |
| `tool.tracking.floor_tau_s` | 60 |  |
| `tool.tracking.rr_alert_iter` | 14 |  |
| `tool.tracking.disc_n_max` | 200 |  |
| `tool.tracking.separability_n_looks` | 10 |  |
| `tool.tracking.gate_cells` | 100 |  |
| `tool.tracking.false_track_flag_per_s` | 0.001 |  |
| `tool.tracking.kappa_iter` | 4 |  |
| `tool.tracking.kappa_step_db` | 0.25 |  |
| `tool.tracking.kappa_mode` | "energy" |  |
| `tool.confirmation.ku_tau_s` | [5e-06, 1e-05, 2e-05, 5e-05, 0.0001, 0.0002, 0.0004, 0.0008, 0.0015] |  |
| `tool.confirmation.ku_n_pulses` | [1, 2, 4, 8, 16, 32, 64] |  |
| `tool.confirmation.ku_pri_s` | [0.0005, 0.001, 0.002, 0.005] |  |
| `tool.confirmation.ku_sig_bw_mhz` | [25.0, 50.0, 100.0, 200.0] |  |
| `tool.confirmation.ku_integrations` | ["COHERENT", "NONCOHERENT"] |  |
| `tool.confirmation.ku_cluster_tx` | ["sequential", "superposition", "partition"] |  |
| `tool.confirmation.ku_cluster_rings` | [2, 3, 4, 5] |  |
| `tool.confirmation.ku_freq_step_mhz` | 10 |  |
| `tool.confirmation.ku_freq_coarse_mhz` | 50 |  |
| `tool.confirmation.ku_freq_quiet_centres` | 3 |  |
| `tool.confirmation.margin_db_max` | 15 |  |
| `tool.confirmation.margin_db_tol` | 0.05 |  |
| `tool.confirmation.s2_touch_step_db` | 0.5 |  |
| `tool.confirmation.n_snr_quantiles` | 16 |  |
| `tool.confirmation.gh_nodes` | 8 |  |
| `tool.confirmation.use_numba` | true |  |
| `tool.redundancy.cover_full` | 0.995 |  |
| `tool.redundancy.cover_min` | 0.01 |  |
| `tool.redundancy.range_tol` | 0.01 |  |
| `tool.redundancy.min_piece_deg` | 1 |  |
| `tool.redundancy.plan_cache_max` | 256 |  |
| `tool.redundancy.relief` | true |  |
| `tool.cost_table.freq_ghz` | 2.8 |  |
| `tool.cost_table.range_km` | [100, 150, 200, 300, 500, 700, 1000, 1500, 2000, 3000, 4000, 5000, 6000, 7000, 8000, 9000, 10000, 12000, 15000, 20000] |  |
| `tool.cost_table.rcs_m2` | [0.1, 1, 10, 100, 1000, 10000] |  |
| `tool.cost_table.v_mps` | [1000, 5000, 12000, 25000] |  |
| `tool.cost_table.theta_deg` | [0, 20, 40, 55, 65, 70, 75] |  |
| `tool.cost_profile.instant_sky_move_deg` | 1 |  |
| `tool.cost_profile.instant_sky_radius_rel` | 0.1 |  |
| `tool.cost_profile.instant_cache_max` | 256 |  |
| `tool.cost_profile.eclipse_rho_step` | 0.01 |  |
| `tool.pattern.r_max_lam_d` | 8 |  |
| `tool.pattern.r_step_lam_d` | 0.01 |  |
| `tool.pattern.phi_step_deg` | 1.5 |  |
| `tool.pattern.fit_tol_db` | 0.05 |  |
| `tool.pattern.far_step_lam_d` | 0.125 |  |
| `tool.sky.eval_step_hpbw` | 0.5 |  |
| `tool.sky.use_numba` | true |  |
| `tool.sky.refine_rise_db` | 0.5 |  |
| `tool.sky.refine_radius_hpbw` | 3 |  |
| `tool.sky.refine_subsamples` | 8 |  |
| `tool.sky.near_r_step_lam_d` | 0.05 |  |
| `tool.sky.near_phi_step_deg` | 10 |  |
| `tool.sky.body_ring_lam_d` | 2 |  |
| `tool.sky.small_body_lam_d` | 2 |  |
| `tool.sky.body_rings_max` | 16 |  |
| `tool.sky.chunk` | 2048 |  |
| `tool.detection.offset_quantiles` | 16 |  |
| `tool.detection.pos_law_step_db` | 0.02 |  |
| `tool.detection.common_nodes` | 12 |  |
| `tool.detection.cum_snr_tol_db` | 0.001 |  |
| `tool.detection.popup_looks_max` | 10 |  |
| `tool.detection.snr_cache_size` | 131072 |  |
| `tool.detection.mean_curve_cache_size` | 8192 |  |
| `tool.detection.position_cache_size` | 32768 |  |
| `tool.detection.masking_offsets_cells` | [1, 2, 3] |  |
| `tool.environment.use_numba` | true |  |
| `tool.environment.aperture_ray_rings` | 3 |  |
| `tool.environment.block_grid_step_uv` | 0.01 |  |
| `tool.environment.struct_noise_dirs` | 20000 |  |
| `tool.environment.clutter_ring_points` | 720 |  |
| `tool.environment.doppler_grid_points` | 4096 |  |
| `tool.environment.clutter_velocity_samples` | 11 |  |
| `tool.environment.surface_class_step_frac` | 0.05 |  |
| `tool.targets.default_type` | "GENERIC" |  |
| `tool.targets.aspect_policy` | "worst" |  |
| `tool.targets.rcs_sizing_sigmas` | 2 |  |
| `tool.frames.q_norm_tol` | 0.001 |  |
| `tool.frames.sky_nav_tol_deg` | 0.5 |  |
| `tool.frames.limb_alt_km` | 0 |  |
| `tool.alerts.mismatch_db_per_pass` | 3 |  |
| `tool.alerts.sky_above_budget_db` | 1 |  |
| `tool.alerts.rr_t0_ratio` | 3 |  |
| `tool.display.window_size` | [2560, 1440] |  |
| `tool.display.grid_res_deg` | 0.5 |  |
| `tool.display.viz_freq_ghz` | 2.8 |  |
| `tool.display.timeline_view_s` | 1 |  |
| `tool.display.pmiss_scenario_trail_s` | 60 |  |
| `tool.display.tactical_class_min_prob` | 0.5 |  |
| `tool.display.view_truth_on` | false |  |
| `tool.display.view_radar_data_on` | false |  |
| `tool.display.view_tac_disp_on` | true |  |
| `tool.display.radar_beams` | false |  |
| `tool.display.radar_s_plots` | false |  |
| `tool.display.radar_ku_plots` | false |  |
| `tool.display.radar_s_plot_data` | true |  |
| `tool.display.radar_ku_plot_data` | true |  |
| `tool.display.radar_false_alarms` | false |  |
| `tool.display.status_load_warn` | 0.8 |  |
| `tool.display.status_load_alert` | 0.95 |  |
| `tool.display.status_lag_warn_s` | 0.5 |  |
| `tool.display.sim_fps` | 60 |  |
| `tool.display.sim_box_text_s` | 0.2 |  |
| `tool.display.sim_auto_max_cells` | 2e+06 |  |
| `tool.display.mouse_turn_deg_px` | 0.125 |  |
| `tool.display.mouse_wheel_factor` | 0.5 |  |
| `tool.display.mouse_turn_smooth_ms` | 40 |  |
| `tool.display.sim_min_camera_m` | 50 |  |
| `tool.display.sim_max_view_margin` | 1.1 |  |
| `tool.display.sim_sun_halo_r` | 4 |  |
| `tool.display.sim_sun_halo_opacity` | 0.7 |  |
| `tool.display.sim_sun_halo_scale` | 0.7 |  |
| `tool.display.sim_sun_limb_u` | 0.6 |  |
| `tool.display.sim_trail_alpha` | 0.9 |  |
| `tool.display.trail_step_s` | 0.5 |  |
| `tool.display.trail_smooth_s` | 2 |  |
| `tool.display.sim_planned_dash_px` | [8.0, 6.0] |  |
| `tool.display.sim_proj_dot_px` | [2.0, 4.0] |  |
| `tool.display.sim_ring_hidden_dot_px` | [3.0, 4.0] |  |
| `tool.display.sim_vel_white` | 0.5 |  |
| `tool.display.sim_vel_arrow_px` | 12 |  |
| `tool.display.select_px` | 54 |  |
| `tool.display.view_key_height_factor` | 2 |  |
| `tool.display.symbol_set` | "Set2" |  |
| `tool.display.box_select_drag_px` | 6 |  |
| `tool.display.box_select_color` | "#E6E6E6" |  |
| `tool.display.box_select_fill_alpha` | 0.08 |  |
| `tool.display.select_color` | "#8a8f99" |  |
| `tool.display.sim_multitrack_px` | 30 |  |
| `tool.display.sim_multitrack_off_km` | 100 |  |
| `tool.display.sim_planet_mark_px` | 3 |  |
| `tool.display.sim_volume_silhouette_px` | 1.5 |  |
| `tool.display.sim_volume_silhouette_color` | "#c8ccd4" |  |
| `tool.display.sim_volume_ambient` | 1 |  |
| `tool.display.sim_volume_diffuse` | 0 |  |
| `tool.display.di_sphere_color` | "#b4b8c0" |  |
| `tool.display.di_sphere_opacity` | 0.06 |  |
| `tool.display.sim_volume_edge_deg` | 30 |  |
| `tool.display.sim_saturn_rings_km` | [74500.0, 140220.0] |  |
| `tool.display.sim_node_px` | 180 |  |
| `tool.display.sim_node_dv_rate` | 50 |  |
| `tool.display.sim_node_accel_rate` | 1 |  |
| `tool.display.sim_node_preview_step_s` | 5 |  |
| `tool.display.sim_view_button_idle` | 0.25 |  |
| `tool.display.identity_colors.friendly` | "#00A8DC" |  |
| `tool.display.identity_colors.hostile` | "#FF3031" |  |
| `tool.display.identity_colors.suspect` | "#FF3031" |  |
| `tool.display.identity_colors.neutral` | "#00E200" |  |
| `tool.display.identity_colors.unknown` | "#FFFF00" |  |
| `tool.display.identity_colors.pending` | "#FFFF00" |  |
| `tool.display.view_common.skybox` | false |  |
| `tool.display.view_common.object_labels` | true |  |
| `tool.display.view_common.object_labels_full` | true |  |
| `tool.display.view_common.symbols` | true |  |
| `tool.display.view_common.grouping` | true |  |
| `tool.display.view_common.events` | true |  |
| `tool.display.view_common.planned_trajectory` | true |  |
| `tool.display.view_common.trails` | false |  |
| `tool.display.view_common.orbital_vector` | true |  |
| `tool.display.view_common.noses` | false |  |
| `tool.display.view_common.mission_volumes` | true |  |
| `tool.display.view_common.volume_labels` | true |  |
| `tool.display.view_common.responsibility_zones` | false |  |
| `tool.display.view_common.celestial_objects` | true |  |
| `tool.display.view_common.celestial_objects_full` | true |  |
| `tool.display.view_common.range_rings` | true |  |
| `tool.display.view_common.domain_of_interest` | false |  |
| `tool.display.view_common.range_projection` | true |  |
| `tool.display.view_common.range_projection_full` | false |  |
| `tool.display.view_common.duration_s` | 30 |  |
| `tool.display.view_common.orbit_duration_s` | 30 |  |
| `tool.display.view_common.track_vel_duration_s` | 30 |  |
| `tool.display.view_global.color` | "#2f7fd1" |  |
| `tool.display.view_global.ship_axes` | true |  |
| `tool.display.view_ship.color` | "#2e9e5b" |  |
| `tool.display.view_ship.ship_axes` | false |  |
| `tool.display.view_orbital.color` | "#d9822b" |  |
| `tool.display.view_orbital.ship_axes` | true |  |
| `tool.display.hold.grid_res_deg` | 2 | deg |
| `tool.display.hold.refresh_s` | 0.5 | s |
| `tool.display.hold.short_frac` | 0.95 | - |
| `tool.display.hold.late_factor` | 1.5 | - |
| `tool.display.hold.minor_share` | 0.02 | - |
| `tool.display.hold.lost_share` | 0.5 | - |
| `tool.display.hold.on_s` | 1 | s |
| `tool.display.hold.off_s` | 2 | s |
| `tool.display.hold.color_transient` | "#ff8c00" | - |
| `tool.display.hold.color_planned` | "#d6453d" | - |
| `tool.display.hold.color_structural` | "#9aa0aa" | - |
| `tool.display.plan_reuse.same_inputs` | true | - |
| `tool.display.plan_reuse.geometry_deg` | 0.1 | deg |
| `tool.display.plan_reuse.radius_pct` | 0.5 | % |
| `tool.display.plan_reuse.closing_mps` | 1 | m/s |
| `tool.display.rt.library_positions_span` | [0.25, 2.0] | - |
| `tool.display.rt.split_res_deg` | 1 | deg |
| `tool.display.rt.sky_body_reuse_deg` | 0.5 | deg |
| `tool.display.rt.sky_body_reuse_dist_pct` | 2 | % |
| `tool.display.rt.sky_closing_reuse_mps` | 1 | m/s |
| `tool.display.rt.rerank_period_s` | 10 | s |
| `tool.display.rt.relief_reuse_deg` | 0.5 | deg |
| `tool.display.rt.relief_reuse_range_pct` | 1 | % |
| `tool.display.rt.sky_coarse_body_deg` | 5 | deg |
| `tool.display.rt.sky_coarse_step_lam_d` | 0.25 | lambda/D |
| `tool.display.rt.relattice_deg` | 5 | deg |
| `tool.display.rt.handover` | true | - |
| `tool.display.rt.reuse_window_s` | 10 | s |
| `tool.display.rt.reuse_grid_per_octave` | 4 | - |
| `tool.display.rt.player_model` | "realtime" | - |
| `tool.display.rt.check_step_s` | 0.5 | s |
| `tool.display.rt.update_period_s` | 10 | s |
| `tool.display.rt.trigger_turn_deg` | 1 | deg |
| `tool.display.rt.trigger_body_deg` | 1 | deg |
| `tool.display.rt.trigger_body_dist_pct` | 2 | % |
| `tool.display.rt.trigger_track_load_pct` | 10 | % |
| `tool.display.rt.trigger_ship_events` | true | - |
| `tool.display.rt.rate_cap_per_s` | 20 | 1/s |
| `tool.display.rt.update_min_spacing_s` | 10 | s |
| `tool.display.rt.start_progress_split` | [0.75, 0.85, 0.92] | - |
| `tool.display.rt.start_progress_refresh_s` | 0.25 | s |
| `tool.display.rt.sky_age_warn_s` | 30 | s |
| `tool.display.rt.sky_age_slow_s` | 60 | s |
| `tool.display.rt.sky_background` | true | - |
| `tool.display.rt.added_volume_budget` | true | - |
| `tool.display.rt.update_worker` | "process" | - |
| `tool.display.rt.update_lag_wall_s` | 8 | s |
| `tool.display.rt.update_lag_min_s` | 1 | s |
| `tool.display.rt.update_lag_max_s` | 80 | s |
| `tool.display.rt.update_timeout_s` | 300 | s |
| `tool.display.rt.update_urgent_turn_dps` | 0.2 | deg/s |
| `tool.display.rt.sky_turn_reuse_deg` | 0.5 | deg |
| `tool.display.track_cost.theta_step_deg` | 0.5 | deg |
| `tool.display.track_cost.range_step` | 1.01 | - |
| `tool.display.track_cost.state_range_step` | 1.01 | - |
| `tool.display.track_cost.tsys_step_db` | 0.1 | dB |
| `tool.display.track_cost.tsys_dir_deg` | 1 | deg |
| `tool.mission_defaults.di_radius_km` | 3000 |  |
| `tool.mission_defaults.eps_min_deg` | -90 |  |
| `tool.mission_defaults.eps_max_deg` | 90 |  |
| `tool.mission_defaults.res_max_m` | 2 |  |
| `tool.mission_defaults.range_min_frac` | 0.1 |  |
| `tool.mission_defaults.popup_delay_s` | 30 |  |
| `tool.mission_defaults.sector.n_targets_peak` | 0 |  |
| `tool.mission_defaults.sector.rcs_m2` | 1000 |  |
| `tool.mission_defaults.sector.swerling` | 1 |  |
| `tool.mission_defaults.sector.range_km` | 2000 |  |
| `tool.mission_defaults.sector.rr_target_s` | 30 |  |
| `tool.mission_defaults.sector.v_close_min_mps` | 1000 |  |
| `tool.mission_defaults.sector.v_close_max_mps` | 5000 |  |
| `tool.mission_defaults.sector.confirm_mode` | "auto" |  |
| `tool.mission_defaults.sector.new_targets_per_rr` | 1 |  |
| `tool.mission_defaults.sector.rx_sll_db` | -25 |  |
| `tool.mission_defaults.sector.fa_per_rr` | 10 |  |
| `tool.mission_defaults.sector.frame` | "inertial" |  |
| `tool.mission_defaults.sector.surface_guard_km` | 10 |  |
| `tool.mission_defaults.box.phi_min_deg` | 0 |  |
| `tool.mission_defaults.box.phi_max_deg` | 90 |  |
| `tool.mission_defaults.box.eps_min_deg` | 0 |  |
| `tool.mission_defaults.box.eps_max_deg` | 60 |  |
| `tool.mission_defaults.cap.phi0_deg` | 0 |  |
| `tool.mission_defaults.cap.eps0_deg` | 20 |  |
| `tool.mission_defaults.cap.radius_deg` | 15 |  |
| `tool.mission_defaults.rect.phi0_deg` | 0 |  |
| `tool.mission_defaults.rect.eps0_deg` | 20 |  |
| `tool.mission_defaults.rect.half_width_deg` | 30 |  |
| `tool.mission_defaults.rect.half_height_deg` | 15 |  |
| `tool.mission_defaults.rect.rot_deg` | 0 |  |
| `tool.mission_defaults.bracket.r_min_km` | 0 |  |
| `tool.mission_defaults.bracket.r_max_km` | 1000 |  |
| `tool.mission_defaults.bracket.n_targets` | 5 |  |
| `tool.mission_defaults.bracket.rr_s` | 2 |  |
| `tool.mission_defaults.bracket.angle_zone_deg` | 0.2 |  |
| `tool.mission_defaults.bracket.range_acc_m` | 10 |  |
| `tool.mission_defaults.bracket.vr_acc_mps` | 5 |  |
| `tool.loop.track_tws_max_level` | 3 | - |
| `tool.loop.track_misses_lost` | 3 | - |
| `tool.loop.track_lost_hpbw` | 2 | - |
| `tool.loop.track_gate_sigma` | 3 | - |
| `tool.loop.track_init_dt_s` | 0.2 | s |
| `tool.loop.track_cluster_hpbw` | 0.25 | - |
| `tool.loop.track_gate_accel_mps2` | 98.0665 | m/s2 |
| `tool.loop.track_gate_dt_max_s` | 10 | s |
| `tool.loop.track_cluster_env_hpbw` | 0.25 | - |
| `tool.loop.track_manoeuvre_p` | 0.99 | - |
| `tool.loop.track_manoeuvre_hold_s` | 5 | s |
| `tool.loop.track_merge_p` | 0.999 | - |
| `tool.loop.track_merge_cycles` | 3 | - |
| `tool.loop.track_split_window_s` | 0.5 | s |
| `tool.loop.char_rcs_window` | 10 | - |
| `tool.loop.char_nis_window` | 5 | - |
| `tool.loop.char_nis_p` | 0.99 | - |
| `tool.loop.plan_identity_rtol` | 1e-09 | - |
| `tool.loop.seed` | 1 | - |
| `tool.loop.play_step_s` | 0.05 | s |
| `tool.loop.snr_table_tol_db` | 0.5 | dB |
| `tool.loop.cal_phase_face_frac` | 0.25 | - |
| `tool.loop.cal_phase_ku_frac` | 0.125 | - |
| `tool.loop.played_rr_percentile` | 99 | % |
| `tool.loop.played_rr_window_s` | 10 | s |
| `tool.loop.rejected_persist_s` | 1 | s |
| `tool.loop.detection_persist_s` | 5 | s |
| `tool.loop.pace_alert_frac` | 0.9 | - |
| `tool.loop.play_speeds` | [0.1, 1.0, 10.0, 30.0, 50.0, 100.0] | - |
| `tool.loop.drift_att_alert_deg` | 1 | deg |
| `tool.loop.drift_sky_alert_db` | 0.5 | dB |
| `tool.loop.beam_sides` | 16 | - |
| `tool.loop.beam_color` | "#1E90FF" |  |
| `tool.loop.beam_opacity` | 0.15 | - |
| `tool.loop.beam_outline_opacity` | 0.5 | - |
| `tool.loop.beam_max_per_frame` | 300 | - |
| `tool.loop.replan_period_s` | 60 | s |
| `tool.loop.ground_sky_step_s` | 1 | s |
| `tool.loop.thermal_step_s` | 0.5 | s |
| `tool.loop.replan_planner` | "LIGHT" | - |
| `tool.loop.repoint_step_s` | 0.01 | s |
| `tool.loop.replan_attitude_deg` | 2 | deg |
| `tool.loop.replan_settle_dps` | 0.5 | deg/s |
| `tool.loop.replan_hold_max_s` | 30 | s |
| `tool.loop.rm_cycle_s` | 0.01 | s |
| `tool.loop.sched_chunk_s` | 0.1 | s |
| `tool.loop.confirm_gate_cells` | 3 | - |
| `tool.loop.merge_range_cells` | 2 | - |
| `tool.loop.merge_hpbw` | 1 | - |
| `tool.loop.confirmed_gate_sigma` | 3 | - |
| `tool.loop.confirmed_gate_range_cells` | 2 | - |
| `tool.loop.confirmed_memory_rr` | 2 | - |
| `tool.loop.range_ambiguity` | true |  |
| `tool.loop.ambiguity_min_pulses` | 1 | - |
| `tool.loop.stray_max_looks` | 8 | - |
| `tool.loop.stray_rx_cluster` | 0.5 | - |
| `tool.sinc.face_tol_pct` | 10 | % |
| `tool.sinc.volume_tol_pct` | 15 | % |
| `tool.sinc.track_tol_pct` | 20 | % |
| `tool.sinc.track_face_tol_pct` | 10 | % |
| `tool.sinc.prob_tol_abs` | 0.03 | - |
| `tool.sinc.fa_tol_sigma` | 3 | - |
| `tool.sinc.fa_tol_pct` | 10 | % |
| `tool.sinc.slice_identity_rtol` | 1e-09 | - |
| `tool.sinc.face_abs_floor` | 0.01 | - |
| `tool.rules.freq_centre_rank` | 0 | - |
| `tool.rules.spacings_hpbw` | [1.4, 2.0, 1.7, 1.3] | HPBW |
| `tool.rules.tx_modes` | ["single", "partition"] | - |
| `tool.rules.narrowest_bandwidth` | false | - |
| `tool.rules.hot_sky_rise_db` | 1 | dB |
| `tool.rules.global_passes` | 2 | - |
| `tool.rules.confirm_replans` | 4 | - |
| `tool.rules.greedy_allocation` | true | - |
| `tool.rules.fixed_modes` | false | - |
| `tool.rules.fixed_modes_classes_km` | [1000.0, 5000.0] | km |
| `tool.rules.fixed_modes_spacings_hpbw` | [2.0, 1.4, 1.4] | HPBW |
| `tool.light.n_pulses` | [1, 2, 4, 8, 16, 32] | - |
| `tool.light.bandwidths` | 2 | - |
| `tool.light.partition_beams` | 4 | - |
| `tool.light.pulse_ratios` | [1.0, 0.333, 0.1, 0.0333] | - |
| `tool.light.spacings_hpbw` | [1.4, 2.0, 1.3] | HPBW |
| `tool.light.global_passes` | 1 | - |
| `tool.light.confirm_replans` | 0 | - |
| `tool.light.reuse_corrections` | 1 | - |
| `tool.light.sky_reuse_deg` | 0.5 | deg |
| `tool.light.sky_reuse_dist_pct` | 2 | % |
| `tool.light.sky_reuse_max_s` | 300 | s |
| `tool.mission_plans.scan_step_s` | 1 | s |
| `tool.mission_plans.sky_trigger_deg` | 2 | deg |
| `tool.mission_plans.sky_trigger_dist_pct` | 2 | % |
