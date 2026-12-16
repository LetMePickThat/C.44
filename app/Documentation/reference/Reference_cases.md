# Reference cases of the frozen model

This document is **generated** by `tools/gen_reference_cases.py`; do not edit it by hand. It holds the reference cases of step 5.6: the verification matrix of the model (part A) and the reference missions of the frozen model (part B). The values of part B come from the test missions: **they are test values, not the performance of the radar**.

- Model version: **V6.55.1**; stamp of the values `abc9158b644fb7fb`; archived on 2026-12-10 at commit `8a990b0`
- Generated on 2026-12-16
- Tests: 553; cited by the design reference: 310; not cited: 243

## A. Verification matrix

For every model of the design reference (`Documentation/reference/design/radar_design.tex`), the tests that its subsection *Validity, limitations and verification* cites, and what each checks (first sentence of the docstring of the test). The kinds of evidence are described in the reference, section *How the model is verified*: closed forms and scaling laws, hand derivations, exactness of the shortcuts, consistency of the caches, Monte-Carlo against the analytic model.

### Antenna model

| Test | File | What it checks |
|---|---|---|
| `test_aperture_derived_from_trsa_build_up` | test_physics.py | 196 bi-band TRSAs (25 x 25 Ku, 5 x 5 S) in an octagon, dead gaps of 0.5 mm (2 mm in the design note, review 0.3; 0.5 mm since step 1.2). |
| `test_special_functions_of_the_taylor_law` | test_physics.py | Bessel functions coded for the Taylor law: J0(0) = 1, J1(2) and the first three zeros of J1 against the tabulated values. |
| `test_tx_beam_of_the_uniform_octagon` | test_physics.py | Uniform octagon: eta 1, HPBW ~1.04 lambda / D_env (0.886 was the rectangular value), nearly circular, first sidelobe ~-15.6 dB; S and Ku sample the same aperture so they agree within 0.1 %. |
| `test_rx_weighting_reaches_each_sidelobe_option` | test_physics.py | Achieved peak sidelobe level within [target - tol, target]; lower level -> lower eta, wider beam. |
| `test_pattern_cache_is_current` | test_physics.py | cache/radar/rf/antenna_cache.json matches the parameter file (else the tool recomputes it at every start). |
| `test_pattern_follows_the_build_up_without_touching_the_cache` | test_physics.py | A smaller octagon -> wider beam in degrees, about the same in lambda / D_env (same shape); a modified copy of the parameter file never rewrites the committed cache. |
| `test_angle_accuracy_is_the_cramer_rao_bound_times_the_margin` | test_physics.py | sigma_u = margin x lambda / (2 pi x_rms sqrt(2 SNR)), independent of the RX weighting; x_rms of a filled octagon ~ D / 4 (disc: R / 2). |
| `test_rx_weighting_only_scales_the_rx_gain` | test_physics.py | Range ratio between two options = (eta ratio)^(1/4), in search (S) and tracking (Ku); positions unchanged. |
| `test_active_mismatch_current_sheet_with_waim` | test_physics.py | \|G_waim\| = \|cos t - cos t_m\| / (cos t + cos t_m), t_m = 45 deg in both bands; one model for S and Ku. |
| `test_grating_lobe_term_explains_the_70_deg_limit` | test_physics.py | Mean pitch (TRSA pitch / TRMs per side) sets the grating lobes; inside the locked scan limits the margin stays positive and the mismatch below the 3 dB alert; at 2.9 GHz / 75 deg (outside the limit) the grating-lobe term adds to the WAIM ... |
| `test_solve_applies_the_mismatch_on_tx_and_rx` | test_physics.py | The scan mismatch loss of solve() is twice the one-pass active mismatch (transmit and receive), in S and Ku. |
| `test_gap_lobes_next_to_the_grating_lobe_match_the_subarray_factor` | test_physics.py | TRSA pitch P = side + gap: lobes at k lambda / P weighted by the factor of the n uniform TRMs of one TRSA. |
| `test_visible_sidelobes_and_held_scan_angle` | test_physics.py | Near the axis the visible sidelobe is the near one; the far gap lobes enter with the scan (worst azimuth). |
| `test_tx_polarisation_purity_ludwig3` | test_physics.py | Linear along e_v: no cross-pol in the principal planes, (1 + cos t) / (1 - cos t) at 45 deg azimuth. |
| `test_s_trm_block_must_divide_the_ku_block` | test_physics.py | A parameter file whose S TRM block does not divide the Ku block of a TRSA is refused at import ('must divide'). |
| `test_face_sector_radius_follows_band_scan_limits` | test_physics.py | The face sector radius is derived from the band scan limits (review 0.3), not a separate figure. |
| `test_tilt_change_propagates_to_the_model` | test_physics.py | The model follows geometry.tilt_deg; the whole tool also needs the 3D model's panels at that tilt, else it refuses the file (test_ship_model_matches_the_locked_dimensions_and_its_placement_is_checked). |
| `test_estimator_constants_share_one_margin_over_the_bounds` | test_physics.py | Angle, k_f, k_r = Cramer-Rao bound x the same 1.13 margin (review 0.3, step 1.1). |

### Transmit chain and power budget

| Test | File | What it checks |
|---|---|---|
| `test_pae_law_per_band` | test_physics.py | pae_sat x tau / (tau + t_edge) x min(1, 1 - a (d - d_ref)); single pulse at d_ref; capped below d_ref. |
| `test_duty_ceiling_on_trains_only` | test_physics.py | The duty ceiling (0.65 in both bands) refuses a pulse train above it, not a single pulse; every candidate train of the optimiser respects it. |
| `test_buffer_droop_and_tau_max_from_the_buffer` | test_physics.py | x = P_pk tau / PAE / E_buf; -10 log(1 - x / 2); the longest pulse sits on buffer_max_fraction = 0.2. |
| `test_longest_pulse_follows_the_trm_buffer` | test_physics.py | The longest S candidate pulse is derived from the buffer (frac x E x pae_sat / P_pk - t_edge), and solve() accepts it. |
| `test_tx_chain_from_its_components` | test_physics.py | PA-output convention: TX_chain = harmonic filter + circulator (shared with RX) + coupler + line. |
| `test_time_on_air_at_least_energy_over_peak_power` | test_physics.py | f_t >= f_e x P_avg / P_pk: a face cannot radiate its energy faster than at full peak power. |
| `test_electrical_budget_and_dissipation` | test_physics.py | The face has P_elec x CHAIN_EFF; each look costs RF / PAE; the heat is electrical - RF (> 0, < electrical). |
| `test_always_on_consumption_and_bus_draw` | test_physics.py | B1-B6: two ADCs and two receive chains per TRM in both bands, beamforming and control; the bus draw adds the pumps and goes through the PSU and the distribution. |
| `test_trm_supply_removes_waveforms` | test_physics.py | C1-C2: a train beyond the TRM supply (mean power or buffer recharge) is refused, a single pulse never. |
| `test_face_power_caps_in_the_mission` | test_physics.py | A: face_elec_mw is an optional cap per face (number, list of 4, 0 = none), each at most the feeder. |
| `test_face_power_above_the_feeder_is_refused` | test_physics.py | Step 4.1: a face cap above the face feeder is refused (the ship total is shared, judged in the budget). |
| `test_cooling_figures_derive_from_the_coolant` | test_physics.py | C1-C3: flux = h x area factor x dT, capacity = flux x emissive area, flow for the rise, inertia and buffer. |
| `test_junction_temperature_model` | test_physics.py | B1-B6: the junction warms with the duty and the train, stays under Tj max over the search spaces (measured: the check is off, duty_max kept); with a weak cooling the check removes the waveform. |

### Band model

| Test | File | What it checks |
|---|---|---|
| `test_edge_law_from_the_band_entries` | test_physics.py | Raised cosine between the core and usable edges (no loss in the core), max edge_derating_db at the edges, averaged over the occupied spectrum (exact integral = numerical mean). |
| `test_signal_must_fit_in_the_usable_band` | test_physics.py | A signal fits only inside the usable band (to 1 MHz at the edge); solve() refuses a signal that leaves it; no edge loss at mid-band. |
| `test_true_time_delay_entry_and_phase_steering_limit` | test_physics.py | Digital TTD: no bandwidth limit with scan; 'none' limits B to c / (D_env sin theta). |
| `test_band_can_be_redefined_in_the_file` | test_physics.py | A wider S band (better TRMs) in the parameter file alone: the model, the optimiser and the search run, and an inconsistent band is refused at load time with a clear message. |
| `test_nothing_playable_outside_the_bands_or_beyond_scan_limit` | test_physics.py | No waveform is playable outside the bands or beyond the scan limit; the edge loss is at least 100 dB just outside a usable band. |

### Receive chain

| Test | File | What it checks |
|---|---|---|
| `test_t_sys_from_the_receive_chain` | test_physics.py | T_sys is derived from [band.<b>.rx] (Friis, cold sky since step 1.5) in both bands: a 1 dB worse S LNA must raise it accordingly. |
| `test_adc_noise_figure_from_the_converter` | test_physics.py | NF = P_FS - (6.02 ENOB + 1.76) - 10 log10(k T0 fs): one more bit = -6.02 dB, +6 dB of full scale = +6 dB; the clipping level follows the full scale and the gain; an analog chain compressing before the ADC is refused. |
| `test_saturation_range_scales_as_rcs_quarter_power` | test_physics.py | The echo per element grows as sigma / R^4: the shortest unsaturated range scales as sigma^(1/4), and at that range the echo sits exactly on the clipping level. |
| `test_polarisation_glrt_replaces_the_placeholder` | test_physics.py | Dual-pol detection looks: one more unknown (the polarisation) = SNR_req(n + 1) - SNR_req(n), n = 1 for a coherent dwell; smaller for long noncoherent trains; TRACK looks: the estimation residual; solve() carries it. |
| `test_isolation_matrix_and_scheduler_rules` | test_physics.py | Same band, other faces: forbidden (sync rule); S harmonic in Ku on the same face: frequency rule; Ku -> S: allowed; the harmonic order follows the bands; 'cancel' is not implemented. |
| `test_solve_scales_with_the_system_temperature` | test_physics.py | Sixteen times the system temperature halves the range (R ~ T^-1/4); the default is the band's T_sys. |
| `test_sky_body_filling_the_front_half_space_adds_its_temperature` | test_physics.py | A body covering the whole front half-space adds T_b (Parseval normalisation of the mean pattern, 2 %). |
| `test_sun_in_the_beam_matches_the_hand_calculation` | test_physics.py | S: the Sun (0.267 deg) is small against the beam: T_b Omega_sun G0 / 4 pi x the mean of a Gaussian main lobe over the disk (within 1 %); Ku: the Sun is wider than the -3 dB beam: most of T_b. |
| `test_galactic_rise_profile_and_worst_case` | test_physics.py | Galactic noise: the rise at the centre and none at the pole of a given galactic frame; without a frame the worst case everywhere, scaled as f^-index. |
| `test_sky_sector_budget_blinds_and_takes_the_quantile` | test_physics.py | Sky test mission: the Sun blinds part of its sector (those positions are not scanned), the budget T_sys is the (1 - short_tol) position quantile of the others, ranges follow it; a sector without bodies only gets the galaxy. |
| `test_invalid_sky_is_refused` | test_physics.py | An unknown body type, an elevation out of [-90, 90] and a galactic frame whose pole and centre are not 90 deg apart are refused, by the validation and by the run. |
| `test_sky_refinement_is_invariant_under_rotation` | test_physics.py | S1-S4: cells near a hot source are evaluated one by one, split into refine_subsamples^2 points (option 3); turning the sky and the sector together about the ship axis by angles off the raster changes the budget T_sys and the blinded ... |
| `test_sky_rotation_drift_is_measured` | test_physics.py | Option 3, point 6: over larger rotations the budget T_sys drifts steadily (about 1.4 % at 2.9 deg), believed physical (the faces stay fixed, so the scan angle and the pattern change) and open until 5.6. |
| `test_refined_cells_are_shared_point_by_point` | test_physics.py | Option 3: a refined cell on the edge of the region blinded around the Sun is scanned for a share between 0 and 1. |
| `test_numba_sky_sums_equal_the_numpy_ones` | test_physics.py | N4: the compiled sums of body_rise_k (small body, near zone, far lobes) equal the numpy path to 1e-12: a small body (Sun) and a large one (Earth, 60 deg), beam axes around each. |

### Waveforms

| Test | File | What it checks |
|---|---|---|
| `test_modulation_choice_and_compression_loss` | test_physics.py | NLFM while f_d,max / B <= 2 % (mismatch 0.1 dB), else LFM: weighting + Doppler loss on the ridge. |
| `test_range_weighting_follows_the_volume_sidelobes` | test_physics.py | Taylor nbar 5 weighting at the volume's RX option: loss, broadening and RMS bandwidth grow with the level; the achieved range sidelobes meet the option; k_r = RANGE_CRLB_KR / RMS ratio; NLFM: no weighting loss. |
| `test_intra_pulse_velocity_mismatch_law` | test_physics.py | Quadratic-phase loss of a filter matched to the wrong velocity grows with n_c = 2 dv tau B / c; the velocity filters for 1 dB scale with the span and with tau B. |
| `test_blind_range_eclipsing_and_unambiguous_pri` | test_physics.py | Blind range c (tau + recovery) / 2; an unambiguous train has PRI >= 2 R / c + tau + recovery (no echo out to R falls on its own pulses); a staggered ambiguous train pays -10 log(1 - (tau + rec) / PRI). |
| `test_sector_range_min_and_resolution_flags` | test_physics.py | The shortest range of interest (given, else a fraction of the range) bounds the pulse length; a value above the range is refused; a range resolution out of reach is flagged, a reachable one is not. |
| `test_frequency_agility_decorrelates_the_target` | test_physics.py | Draws = floor(df / (c / 2L)) + 1; a declared SW1 tends to SW2 (Gamma shape n) when every pulse is a draw. |
| `test_agile_variants_fit_the_band` | test_physics.py | Frequency-agile candidates are non-coherent trains of at least two pulses whose occupied band fits the usable band. |
| `test_multibeam_values_and_modes` | test_physics.py | Multibeam: superposition losses 0.4 / 0.6 / 0.8 dB for 2 / 4 / 8 beams, partition and TDM lossless, invalid beam counts and modes refused, TDM not offered to the optimiser. |
| `test_superposition_range_is_the_scaled_one_beam_range` | test_physics.py | The optimiser derives a superposition's range from its one-beam twin (P / B, table loss): same as solve(). |
| `test_partition_beam_gain_and_lattice` | test_physics.py | Half: 2450 TRMs, P / 2 and G / 2, cell x1.85 (widened beam along the cut); quadrant 1225, x3.43; both halves the same beam rotated by 90 deg, so one cut is searched; positions per dwell = B x the cell ratio. |
| `test_time_multiplex_blocks` | test_physics.py | Q1: B full-power pulses back to back: blind range c B tau / 2, duty and PAE on B tau, one beam's energy per position, B positions per dwell; refused when B tau / PRI exceeds the duty ceiling. |
| `test_search_space_holds_the_short_and_long_pulses_and_wide_bands` | test_physics.py | The candidate pulses include 5 us to the longest the band allows and bandwidths up to 200 MHz; the blind range of 10 us is under 2 km. |
| `test_pulse_shortening_costs` | test_physics.py | 'No excess energy' (Q4, Q5 a): the pulse is cut to s tau, PAE of the shortened pulse, floor tau B >= 1. |
| `test_doppler_weighting_option` | test_physics.py | Q5: Taylor -30 / -40 dB Doppler weighting on coherent trains only, its loss in the budget. |

### Signal processing

| Test | File | What it checks |
|---|---|---|
| `test_coherent_blocks_replace_the_coherence_floor` | test_physics.py | Step 2.2: no cap any more; a long coherent train is cut into the blocks minimising SNR_req(M) + block coherence loss; noncoherent and fast-fluctuating targets integrate pulse by pulse; the loss keeps growing. |
| `test_oscillator_phase_noise_through_the_round_trip` | test_physics.py | One LO for TX and RX: the round trip filters its noise (nothing at tau_rt = 0); with the photonic-class table the loss is negligible; a 40 dB worse LO raises the variance 10^4 times; the Doppler floor is an output. |
| `test_velocity_bank_loss_and_hypotheses` | test_physics.py | Bank step: 1 dB at half a step; the mean over the step is below it; more span -> more hypotheses; a TRACK look has one hypothesis; a single pulse only sees the intra-pulse term; a long noncoherent dwell needs a dense bank. |
| `test_straddle_and_cfar_follow_the_processing_entries` | test_physics.py | Straddle shrinks with the grid factors, the CA-CFAR loss with the reference cells; the lumps are gone. |
| `test_false_alarms_count_independent_cells` | test_physics.py | Confirmation budget: false alarms = positions x independent cells x Pfa, cells = range from range_min x Doppler cells of a block x velocity hypotheses x angle cells. |
| `test_target_coherence_time_drives_the_coherence_loss` | test_physics.py | A fast-rotating long target loses more coherence than the default, a still one almost none, and Ku loses more than S. |
| `test_coherent_requirement_independent_of_pulse_count` | test_physics.py | With coherent integration the SNR required of the integrated signal does not depend on the pulse count. |

### Detection criterion

| Test | File | What it checks |
|---|---|---|
| `test_exact_laws_match_the_closed_forms_and_shnidman` | test_physics.py | SW1 on one sample = 10 log(ln Pfa / ln Pd - 1) at any Pfa; SW1 = SW2 and SW3 = SW4 on one sample; Shnidman within 0.5 dB where it is valid; Pd grows with SNR and N. |
| `test_cumulative_criterion_and_averaged_pd` | test_physics.py | Denser looks (smaller q = v RR / R) need less SNR at R; the averaged Pd costs more than a perfectly centred target; solve() with cum meets the cumulative target exactly at the requirement range. |
| `test_false_alarm_policy` | test_physics.py | 'fa_rate': Pfa per cell = rate / (positions x cells), bounded, on 1/20 decade; 'pfa_cell': detection.pfa; a fixed search lattice (no dithering) is refused. |
| `test_echo_loss_in_the_cumulative_criterion` | test_physics.py | Return on 3.2 / 5.2 from step 5.4: an echo lost whole with probability rho multiplies each look's Pd by 1 - rho; the required SNR rises, and a single look cannot meet a Pd above 1 - rho. |
| `test_an_appearing_target_takes_n_looks_at_the_same_range` | test_physics.py | A target that appears (user, 13 November 2026): N independent looks at one range meet the cumulative Pd when each meets 1 - (1 - Pd)^(1/N); more looks need less SNR each; the look count chosen in the delay is the least load (N x SNR) ... |
| `test_limb_watch_geometry_and_resolution` | test_physics.py | The limb watch (user, 13 November 2026): band 0 .. depression(h_min) - depression(h_max), range = the farthest emergence, a shorter time in the band for a faster target; resolved into the box, the range and the revisit. |
| `test_mc_single_look_matches_the_exact_law` | test_physics.py | Step 5.4 B6: one look (q = 0 through a revisit of 0 s) of a steady and a Swerling 1 target, no position loss: the drawn Pd falls in the 99.9 % interval of the exact law of detection.pd_at. |
| `test_mc_reproducible_and_matches_the_analytic_criterion` | test_physics.py | Step 5.4 G1 + B4: the same seed gives the same draws; with every position loss drawn anew at each look (the analytic assumption) the cumulative Pd of targets at the required SNR is the criterion's 0.9 within its 99.9 % interval; with the ... |
| `test_mc_hex_reduction` | test_physics.py | Step 5.4 M1: a point reduced into the hexagonal cell is its offset to the nearest lattice site (inside the cell of radar_model._hex_cell_points, same for a point moved by a lattice vector). |
| `test_single_look_pd_by_index_matches_interp` | test_physics.py | E3: pd_single interpolates by index on the regular grid: np.interp to rounding, flat beyond the grid ends. |

### Target models

| Test | File | What it checks |
|---|---|---|
| `test_target_library_classes_and_derived_values` | test_physics.py | Every class of the file is loaded; T0 = lambda / (2 L omega); the RV seeker optics add max(pi (2f)^2, eta_r 4 pi A^2 / lambda^2) to the frontal RCS (about 1.3 m2 in S, 14 m2 in Ku with the class means). |
| `test_sizing_rcs_and_rv_sized_on_its_body` | test_physics.py | Decisions 1a and 2 (user, 28 October 2026): a class is sized at its mean RCS - rcs_sizing_sigmas x its spread (body and optics); the RV on its body only; physical() gives the class as it is (true targets, recognition, saturation); a sector ... |
| `test_target_class_added_in_the_file_only` | test_physics.py | A new class needs no code change; an incomplete class is refused at load time with a clear message. |
| `test_sector_target_resolution` | test_physics.py | No class: the sector's RCS and Swerling (default 1) with the default class for the rest (former behaviour); a class: its values, each overridable by the sector. |
| `test_fluctuation_shape_of_a_look` | test_physics.py | Declared case: k = 1, 2, n, 2n (inf for SW0); class: family x min(n, 1 + T_obs / T0); both x the polarisation diversity (1 + rho)^2 / (1 + rho^2); the Gamma-shape laws reproduce the Swerling cases exactly. |
| `test_depolarisation_gain_and_acceleration_bank` | test_physics.py | The dual-pol receiver collects 1 + rho of the copolar energy; the acceleration bank grows with a_max and a TRACK look knows the acceleration. |
| `test_os_cfar_and_masking_outputs` | test_physics.py | OS-CFAR costs more than CA-CFAR on homogeneous noise and less with fewer cells; masking envelopes: unweighted Doppler -13.26 dB beyond one cell, range at the volume's sidelobe level far out. |
| `test_hop_decorrelation_of_a_dominant_scatterer` | test_physics.py | Step 5.7, B8: a frontal class decorrelates over its frontal depth (c / 2L), and the share beta of the variance that a hop does not decorrelate bounds the gain: beta = 0 the former model, beta = 1 no gain from the hop. |
| `test_common_part_of_the_power_across_frequencies` | test_physics.py | Step 5.7, B8 pass 2: G = beta A + (1 - beta) B'; A (common to the frequencies) and B' share the variance of the look (beta^2 / k_a + (1 - beta)^2 / k_b = 1 / k_look); none without beta; the Gauss-Laguerre nodes of A keep its mean and ... |
| `test_aspect_table` | test_physics.py | F6: an RCS(aspect) table scales the RCS at the class offset (the 'track' frame of F8 removed, 12 November 2026: an inertial cap at the designation). |
| `test_aspect_policies_and_spreads` | test_physics.py | B: worst = least total RCS over every presentation, mean = solid-angle mean, frontal = at the offset; the library keeps its detection RCS (worst is the frontal value of the tables, the RV is frontal); the spreads lower the RCS and ... |
| `test_sector_with_a_target_class_runs_and_is_valid` | test_physics.py | A sector given by a target class only is valid and runs with the class RCS at its frequency and fluctuation; an unknown class is refused. |

### Environment

| Test | File | What it checks |
|---|---|---|
| `test_structure_cache_is_current` | test_physics.py | cache/radar/rf/structure_cache.npz matches the [ship] geometry (else the tool recomputes it at every start). |
| `test_ship_model_matches_the_locked_dimensions_and_its_placement_is_checked` | test_physics.py | The 3D model gives the locked length and width; a dimension, an aperture station or a tilt that no longer match the model are refused at load time with a clear message; the 3D view shows the model's own triangles. |
| `test_ray_casting_on_the_model` | test_physics.py | The exact cone test equals a brute-force Moller-Trumbore intersection on random rays; a ray toward the axis at the widest radiator tier meets it at its tip (radiator material); a ray ahead of the nose meets nothing. |
| `test_structure_masks_no_owned_direction_and_the_radiators_are_hidden` | test_physics.py | With the 25 deg forward tilt, the structure blocks only directions owned by another face (theta 71 to 90 deg from this face's normal) and the faces never see the radiator wings. |
| `test_surface_shadow_and_clutter_geometry` | test_physics.py | Distance to a surface along its centre direction = D - R; the clutter needs the iso-range ring (d_min < r < horizon); the clutter-as-noise factor 1 / (1 - x) is infinite (clutter-limited) at x >= 1. |
| `test_jammers_main_lobe_sidelobes_and_nulling` | test_physics.py | A SOJ_SHIP at 10 000 km: J/N about +57 dB in the main lobe (S), its sidelobe level nulled by 40 dB. |
| `test_burn_through_scales_and_cfar_variants` | test_physics.py | R_bt ~ sqrt(energy / EIRP density); GO-CFAR exact loss between CA and OS at 1024 cells (0.051 dB), 0.76 dB at 64. |
| `test_self_protection_jammer_in_the_range` | test_physics.py | Q11: S = SNR (N + J), J ~ 1 / R^2: 1 / R^4 = 1 / R_n^4 + 1 / (R_bt^2 R^2), below both ranges; the superposition shortcut keeps it exact (R_bt x (1 / (B L))^(1/2)). |
| `test_doppler_residual_of_the_clutter` | test_physics.py | Q4-Q8: no rejection without the scenario's closing speed or without a coherent block; a clutter spectrum filling the PRF leaves the filter's noise bandwidth; a narrow one far from the target is rejected, more with a weighting; the residual ... |
| `test_subaperture_clutter_pattern_tables` | test_physics.py | Q3: the tabulated 2D pattern of a sub-aperture matches the direct sum (main lobe, sidelobes, both half planes). |
| `test_clutter_gain_restores_the_look_pd` | test_physics.py | R1 b1: G = 1 without clutter, grows with the clutter, inf beyond what any power beats; the velocity-averaged Pd at s* G with the clutter equals the look's Pd without it. |
| `test_requirement_brought_back_to_the_surface` | test_physics.py | Q9, R2 c2: d - guard (guard = max(surface_guard_km, resolution)), rounded UP on 5 % of the range; <= 0: no volume; one class per pointing. |
| `test_clutter_by_blocks_is_the_same_sum` | test_physics.py | E2 (14 November 2026): the surface clutter summed by blocks of directions (memory: 19 GB in one matrix for a whole-sphere volume near the Moon) gives the same values as in one block, with and without a sub-aperture; on the numpy path (the ... |
| `test_environment_per_waveform_outputs` | test_physics.py | mission_environment: the self-protection jammer puts E_RV_SPJ's 500 km out of the search's reach (best burn-through below it), so the sector is planned against the noise alone and flagged for a Ku burn-through search (R5 b); the Earth ... |
| `test_surface_data_survive_a_full_sky_cache` | test_physics.py | The S surface data are kept with their sky summary even when the summary cache is cleared on insertion (a long process running every mission, as tests/update_snapshots.py). |
| `test_environment_mission_outputs` | test_physics.py | mission_environment (test values only): Earth clutter and shadow, a self-protection jammer below the required range, stand-off jammers blinding a few positions, objects added to the confirmation, Faraday output. |
| `test_compiled_clutter_matches_the_numpy_path` | test_physics.py | Phase 0 of the migration (user, 5 December 2026): the compiled surface clutter sums give the numpy values to 1e-10 (the order of the sums only), for the Moon and the Earth, three ranges of the visible ring, S and Ku, two RX sidelobe ... |

### Radar equation and loss budget

| Test | File | What it checks |
|---|---|---|
| `test_model_selftest_passes` | test_physics.py | The self-test of radar/rf/radar_model.py (its own closed-form checks) passes in the process. |
| `test_model_cli_selftest` | test_physics.py | The same self-test from the command line (radar_model.py --selftest) ends with ALL TESTS PASSED. |
| `test_range_scales_as_rcs_quarter_power` | test_physics.py | Radar equation: 81 times the RCS gives 3 times the range (R ~ sigma^1/4), to 1e-12, for the S search and Ku track and confirmation waveforms. |
| `test_range_scales_as_peak_power_quarter_power` | test_physics.py | 16x the S TRM peak power -> 2x the range (R ~ P^(1/4)), and the change reaches solve() from the parameter file. |
| `test_range_independent_of_face_electrical_power` | test_physics.py | Electrical power sets the average-power budget, not the peak power of a look. |
| `test_range_decreases_with_scan_angle` | test_physics.py | The long-range search range of the ST class falls strictly with the scan angle, 0 to 75 deg by 5 deg. |
| `test_total_losses_are_the_sum_of_the_terms` | test_physics.py | The total loss of solve() is the sum of its terms in dB, and every loss of the band appears among them. |

### Search optimiser

| Test | File | What it checks |
|---|---|---|
| `test_frequency_grid_is_derived_from_the_band_and_the_exclusions` | test_physics.py | The centre grid spans the usable band; a signal fits only in a free fragment; every fragment keeps a centre in the coarse pass. |
| `test_two_pass_frequency_search_matches_the_exhaustive_one` | test_physics.py | The two-pass frequency search finds the exhaustive optimum (one lattice spacing: the frequency search is tested, not the spacing choice, which test_optimiser_keeps_the_cheapest_spacing covers; the quiet-spectrum shortcut A6 is switched off ... |
| `test_quiet_spectrum_evaluates_few_centres_and_stays_near_the_full_search` | test_physics.py | A6 (25 October 2026): with no exclusion and no jammer, FREQ_QUIET_CENTRES centres spread over the core band; the plan stays within 3 % of the full two-pass search (one lattice spacing). |
| `test_ties_are_broken_deterministically` | test_physics.py | snap() merges values within rounding (1e-13 relative) so that ties between candidates are broken the same way on every machine. |
| `test_invalid_spectrum_inputs_are_refused` | test_physics.py | Invalid spectrum inputs (an exclusion with lo >= hi or an unknown band, a candidate frequency outside the band or where no signal fits) are refused with their message. |
| `test_exclusions_move_the_frequency_and_are_flagged` | test_physics.py | A spectrum exclusion moves the occupied band out of it and is flagged; free fragments too narrow for any signal give NO_WAVEFORM. |
| `test_pruning_of_dominated_candidates_is_exact` | test_physics.py | Removing the dominated candidate waveforms leaves the plan unchanged (objective to 1e-9, same short-pulse fraction). |
| `test_lattice_spacing_threads_through_the_model` | test_physics.py | E7: positions go as 1 / s^2, RX beams per position as s^2, the TX grid loss grows with s, solve() and the sector positions follow the spacing given. |
| `test_optimiser_keeps_the_cheapest_spacing` | test_physics.py | E7 a: the plan of a sector is the best over every spacing (here at one forced centre). |
| `test_pulse_scale_never_above_full_pulse` | test_physics.py | pulse_scale is reported at full precision (step 5.7, B11; was rounded to 3 decimals) and never above 1. |
| `test_no_frequency_above_scan_break_when_it_leaves_sky_unscanned` | test_physics.py | Optimiser rule (SPEC v2 defect 3): a frequency that leaves more of the sector unscanned never wins. |
| `test_parallel_run_equals_sequential` | test_physics.py | The parallel and sequential runs agree. |
| `test_plans_side_by_side_equal_the_loop` | test_physics.py | Phase 0 of the migration (user, 6 December 2026): the relief with the plans of its volumes computed side by side in threads (radar/plan/optimizer.side_by_side, its caches shared under a lock) is identical to the bit to the relief planned ... |
| `test_optimiser_solve_path_is_bit_identical_to_solve` | test_physics.py | E1: solve_base (cached) + solve_look, without the diagnostics, gives the optimiser exactly what solve() gives, over pulse trains, integrations, TX modes, Doppler windows, Pfas, criteria, jammers, lattices and the Ku looks. |
| `test_flight_table_spreads_over_the_band_and_flags_degraded` | test_physics.py | P5: the chosen plan first, then plans spread over the band (farthest frequency first), at most flight_table_entries_max; a plan with more of the sector unscanned or more positions short is kept, degraded. |
| `test_flight_table_keeps_the_search_after_a_forced_plan` | test_physics.py | P5: a sector re-planned on one forced centre keeps the table of its search, the forced plan in place of the entry nearest in frequency. |
| `test_positions_times_cell_area_is_sector_area` | test_physics.py | Search positions x beam cell area = sector area, in (u, v), at 2.7, 2.8 and 2.9 GHz. |
| `test_faces_partition_the_scanned_sphere` | test_physics.py | Every face owns part of the raster and no owned direction lies beyond the face sector radius. |
| `test_search_has_the_rx_grid_loss_and_counts_rx_beams` | test_physics.py | Step 2.3: the search lattice cell and the RX beam lattice enter the averaged Pd ('positions'); their mean losses are given (real patterns, close to the Gaussian 1.672 s^2 dB); RX beams per position at 1.4 HPBW. |
| `test_eps_window_only_removes_positions` | test_physics.py | An elevation window can only remove search positions; the full window gives the full count. |
| `test_eps_window_is_not_written_into_the_model` | test_physics.py | Mission inputs are passed explicitly; running a mission leaves the model's defaults untouched (one frequency per sector: the run, not the search, is tested). |

### Confirmation and active tracking in Ku

| Test | File | What it checks |
|---|---|---|
| `test_confirmation_probability_grows_with_margin` | test_physics.py | The KU1+7 confirmation success grows with the SNR margin, Swerling 1 and 3. |
| `test_ku_centres_follow_the_band_and_the_exclusions` | test_physics.py | A2, A5-A7: centres usable_lo + k x 10 MHz with the narrowest Ku signal inside; the coarse 50 MHz step plus the centre-most centre of each free fragment; forced centres checked. |
| `test_ku_cluster_superposition_loss_is_interpolated` | test_physics.py | C2: 7 beams between the 4- and 8-beam entries of [multibeam], in log2 of the count (0.76 dB); the search table keeps its own entries. |
| `test_ku_scan_factor_is_common_to_the_waveforms` | test_physics.py | The Ku range at a scan angle is the broadside range x h(f, theta), the same for every waveform (exact). |
| `test_ku_look_is_shortened_to_its_need` | test_physics.py | B5: the chosen look just reaches the range: pulse shortened at saturated PAs (scale <= 1, floor tau B >= 1), its energy = P_pk x n x tau' / PAE of the shortened pulse; its reach is at least the range asked. |
| `test_confirmation_margin_is_solved_continuously` | test_physics.py | B6: the margin found is the smallest reaching p_min within the tolerance (success grows with the margin). |
| `test_single_look_pd_uses_the_exact_law` | test_physics.py | E4: the confirmation statistics use the exact detection laws; SW1 matches its closed form. |
| `test_s2_touch_is_an_s_confirm_waveform_and_promote_is_gone` | test_physics.py | D1-D2: CONFIRM is allowed in S (the S2 touch); PROMOTE is not a role any more. |
| `test_harmonic_cover_of_the_ku_channel` | test_physics.py | A3: the share of the Ku channel the S harmonics cover is reported (a scheduler time rule, not a frequency rule). |
| `test_s2_gains_kept_per_touch_grid_are_exact` | test_physics.py | E2: s2_vec with the beam gains kept per touch grid equals the direct computation (bit-identical), on a cache miss and on a hit; on the numpy path (the compiled one: test_compiled_s2_statistics_match_the_numpy_path). |
| `test_confirmation_with_a_common_part_matches_the_draws` | test_physics.py | Step 5.7, B8 pass 2: the Ku looks of a confirmation (cluster beams, attempts) share the common part of the RV power: the success falls against independent looks, a second attempt gains less, and the analytic statistics (nodes of A) match ... |
| `test_singer_model_is_consistent` | test_physics.py | A1: the discretised Singer model: F of a constant-acceleration model for a long time constant, Q symmetric and positive, the steady filtered covariance below the predicted one. |
| `test_allowed_measurement_meets_the_requirement_and_shrinks_with_the_period` | test_physics.py | A7: the largest measurement error meets the predicted-angle requirement exactly; a longer period or a manoeuvring class allows less. |
| `test_track_state_floors_and_feasibility` | test_physics.py | E4-E6: a requirement tighter than the measurement floor cannot be held; a shorter period helps. |
| `test_pointing_law_and_cluster_cell` | test_physics.py | B1 / B4: the pointing error costs more as it grows; the cluster cell law is a fixed loss. |
| `test_track_look_banks_and_coupling_residual` | test_physics.py | B3 / E1 / E2: a TRACK look covers the velocity span and the acceleration it is given; the range accuracy pays the range-Doppler coupling residual of long pulses. |
| `test_attenuator_steps` | test_physics.py | E3: attenuation on its steps, None beyond the largest; the attenuated unsaturated range. |
| `test_track_loss_chain` | test_physics.py | B7: no loss with perfect looks; with a constant Pd the loss per update follows the renewal chain. |
| `test_initiation_converges` | test_physics.py | C1-C3: a track settles in a finite number of looks, more for a manoeuvring class at a tight zone. |
| `test_discrimination_indices` | test_physics.py | F1-F5: RV and decoy are told apart; more looks never hurt; Faraday uncertainty weakens the depolarisation index unless the TX polarisation is switched. |
| `test_intermittent_filter_and_kappa` | test_physics.py | Return on 3.3 from step 5.4: misses widen the steady prediction (pd < 1), pd = 1 is the plain Riccati; with_kappa lowers the noise parts by sqrt(kappa) and leaves the filter (what the filter sees is the allowed error). |
| `test_fast_initiation_chain` | test_physics.py | Return on 3.3 from step 5.4 (H5): the initiation chain; two looks to detect, Pd 0.9 without degradation, three misses lose the attempt: loss 1 - P(two hits before three misses in a row), looks and time include the misses. |
| `test_fast_initiation_keeps_the_pointing_and_lengthens_the_steps` | test_physics.py | Return on 3.3 (H1, I1): from a hand-over with an unknown transverse velocity (v_close / 3), every initiation look is pointed within init_pointing_max_hpbw where the shortest interval allows it, the intervals grow, the last one is at most ... |
| `test_initiation_hop_frequencies` | test_physics.py | Return on 3.3 (H1): independent Ku frequencies spaced c / 2L in the core band: many for a 100 m ship, about five for a 1.5 m object, one when the length is unknown; an exclusion over the core band leaves fewer. |
| `test_initiation_research_cluster` | test_physics.py | Lever D (D2-D3): the re-search rings cover RESEARCH_SIGMAS sigma per axis with the fewest beams (1, 7, 19, 37), capped at RESEARCH_MAX_BEAMS with the coverage it leaves; the weighted chain counts a re-search as its beams. |
| `test_initiation_chain_over_the_common_part` | test_physics.py | Step 5.7, B8 pass 2: the initiation chain averaged over the nodes of A: the same miss at every node gives the plain chain back; misses concentrated on the low nodes (a miss announces another on the next frequency) lose more attempts than ... |
| `test_tracking_loads_add_up` | test_physics.py | Per face, the energy load is the need over the face's limit, the S and Ku times add search, confirmation, tracking and calibration, and the load is the largest of them. |
| `test_mc_confirmation_matches_the_analytic_success` | test_physics.py | Step 5.4 M2-4: fed with the analytic detected-SNR quantiles and independent looks (T0 = 0), the drawn KU1+7 and KU7 successes fall in the 99.9 % interval of tracking.ConfirmStats (the same Gaussian errors, averaged). |
| `test_mc_batch_kalman_reaches_the_steady_covariance` | test_physics.py | Step 5.4 M3: the batch Kalman of the Monte-Carlo, fed each period with probability pd_update with the allowed angle measurement of a bracket, settles to the steady predicted cross-range error of trackmodel.TrackState (RMS of the drawn ... |
| `test_start_bracket` | test_physics.py | C6: tracks start in the bracket covering the confirmation range, else in the farthest one. |
| `test_compiled_s2_statistics_match_the_numpy_path` | test_physics.py | Phase 0 of the migration (user, 5 December 2026): the compiled Ku part of ConfirmStats.s2_vec gives the S2 success and look energies of the numpy code to 1e-12, over the margin grid, for a Swerling case and a Gamma shape, the 7-beam and a ... |
| `test_compiled_ku_statistics_match_the_numpy_path` | test_physics.py | Phase 0 of the migration (user, 5 December 2026): the compiled ConfirmStats.ku gives the KU1+7 and KU7 success and look energies of the numpy code to 1e-12 over the margin grid (Swerling 1 and a Gamma shape, the 7-beam, superposed and ... |
| `test_target_tracked_within_its_sigmas_and_engines_equal` | test_track.py | A confirmed target opens one track (a new track starts at the CMS's start level, Ku); held 120 s, its estimate stays within 3 sigma of the truth; it is never confirmed again; both engines give the same tracks. |
| `test_vanishing_target_lost` | test_track.py | A target that vanishes at 30 s: its track lost (missed Ku updates or its uncertainty), never dropped silently. |
| `test_tws_then_ku_by_the_cms_level` | test_track.py | L0 (TWS: its volume revisits faster than the level's period): no Ku update, held by the search's detections; the CMS raising it to L6 switches it to Ku updates. |
| `test_hand_over_between_faces` | test_track.py | A Ku track crossing from one face to the next is updated by whichever face sees it (no loss). |
| `test_l10_given_by_the_cms_only` | test_track.py | L10 = L9 with a 0.1 s period, above the score's levels; the provisional CMS gives it to a close RV at L9. |
| `test_plan_tws_track_costs_no_ku` | test_track.py | C: a track held in TWS (level <= 3, its volume revisiting fast enough, inside it) costs nothing on the Ku timeline in the plan; the same track at L5 is a Ku track. |
| `test_characterisation_measures_only` | test_track.py | G1: the radar characterisation of a held target from its measures only: its S and Ku RCS near the truth's (15 dBsm, no fluctuation in this oracle), no manoeuvre detected on a constant-velocity target, its speed; the report carries no class ... |
| `test_cms_classes_from_the_radar_measures` | test_track.py | G2: the CMS's probable classes from the radar's measures only (Bayes over the library, floor): a steady 0.135 m2 object that never manoeuvres reads DECOY; the same RCS fluctuating and manoeuvring reads RV; a tiny fluctuating one DEBRIS; a ... |
| `test_cms_classes_reach_the_tracks` | test_track.py | G2 in the play: the radar's report carries measures only, the CMS's classes come back with its level (display); both engines alike (test_target_tracked... compares the whole tracks). |
| `test_cms_behaviour_separation_and_manoeuvre` | test_track.py | G3: a track first seen young within sep_km of a known one is a separation (the cue on both, raising the intent); one born far, or seen first when old, is not; a manoeuvre statistic raises the score. |

### Scheduler

| Test | File | What it checks |
|---|---|---|
| `test_priorities_and_latency_requirement` | test_physics.py | Priorities of the search volumes (P1 when self-protection, else P4_n) and the latency requirement. |
| `test_priority_queue_and_shedding` | test_physics.py | Cobham waits grow with the priority rank; shedding stretches P4 (lowest sub-priority first), then P3, and declares the mission infeasible when P0-P2 alone exceed the time. |
| `test_synthetic_timeline_serves_priorities` | test_physics.py | The greedy timeline serves the calibration at once and keeps the updates on time when the face is light. |
| `test_scheduler_mission_keys` | test_physics.py | Invalid scheduler keys of a sector (self_protection, search_priority, latency_max_s) are refused. |
| `test_bit_reversed_morton_is_prefix_uniform` | test_physics.py | V1: on a square grid of 32 x 32 points, the first 4^k pointings fall one in each of the 4^k sub-squares. |
| `test_lattice_shifts_and_counts` | test_physics.py | V2: the shifted lattices of a uniform region have about the same number of points, area / cell area. |
| `test_scheduler_timeline_replayed_as_built` | test_physics.py | 5.5 B (user, 13 November 2026): the Timeline window replays the scheduler's synthetic timeline from an exact result; the replay gives back, face by face and band by band, the figures the run stored (same classes, same draws), and its ... |
| `test_mc_greedy_matches_the_scheduler_rule` | test_physics.py | Step 5.4 M2-1: the drawn timeline serves by priority then deadline without preemption, as scheduler._timeline: a P2 task released during a long P4 dwell waits for its end, then goes before the next P4. |

### Compute and data

| Test | File | What it checks |
|---|---|---|
| `test_compute_look_cost_by_hand` | test_physics.py | B1-B4: one S pulse of 1 ms PRI at 100 MHz, one beam, no bank: each function counted from the file's values. |
| `test_compute_budget_invariants` | test_physics.py | C4, D1, F2: power = static + operations + transport, capacity from the ceiling, the scheduler's latency holds the processing latency; peak beams >= mean beams. |
| `test_compute_partition_dwell_beams` | test_physics.py | A3: a partition's RX beams field is per TX beam (sub-aperture): the dwell forms field x b_tx beams; the other modes field x positions per dwell. |
| `test_compute_memory_counts` | test_physics.py | Memory: per face, buffers = the sum of the bands' peaks, against the file's capacity and bandwidth. |

### Re-pointing in flight

| Test | File | What it checks |
|---|---|---|
| `test_repoint_navigation_error_by_hand` | test_physics.py | C1-C2: error of a transmission from the file's navigation values, its two-way loss in every band's losses, the acceleration that reaches the tolerance gives exactly the tolerance. |
| `test_repoint_lever_arm_by_hand` | test_physics.py | The apertures 59.3 m from the centre of gravity: speed, acceleration, error left and coherent loss. |
| `test_repoint_migration_skips_ship_frame_and_flags_overload` | test_physics.py | D1-D2: a ship-frame volume never migrates; a volume whose face load would overload its neighbour is flagged. |
| `test_turning_the_ship_turns_the_faces` | test_physics.py | Volumes and sky fixed in ICRF, ship turned 90 deg about its axis: face k now does what face k+1 did (within the small asymmetry of the structure: radiator wings on +/-X, and the sampling of the sky noise, whose blocks are not invariant by ... |

### Load control

| Test | File | What it checks |
|---|---|---|
| `test_resume_after_an_interruption` | test_progress.py | P7 (user, 7 December 2026): every part of the exact calculation written as soon as it is done; a run interrupted after k parts, then run again, resumes after the last part done (parts read back, fewer written) and gives the result of an ... |
| `test_rule_enough_resources_serves_every_demand_at_least_cost` | test_physics.py | Every demand at full service; a share two faces scan goes to the cheaper face (B2), nothing moved. |
| `test_rule_ship_short_serves_the_tiers_in_order_and_loses_range_first` | test_physics.py | Ship pool short (6.4 MW under the ceiling): P1 in full, the P4 volumes at a common level m = 0.6, their range m^(1/4) (A1, A4), their revisit kept; m below rho_min^4: range at rho_min, the revisit stretched (A2). |
| `test_rule_moves_overlap_shares_to_the_neighbouring_face` | test_physics.py | A face capped by the operator (1 MW under the ceiling): the overlap shares it cannot serve go to the neighbour at their higher cost (B1), the volume at full service. |
| `test_rule_progressive_filling_and_spare_to_the_revisits` | test_physics.py | Same tier: a volume on a capped face held at what the face allows, the other rising on what it cannot use (no under-use); the spare shortens the revisit of the one allowed to (D1), up to the ship pool here. |
| `test_rule_time_budget_binds_and_never_shed_tiers_flag_the_mission` | test_physics.py | The Ku time of a face is a resource of its own (C1): a track bracket held at 0.8 / 1.6 of its load; a P2 confirmation not served in full makes the mission not tenable; a share no face scans is reported. |
| `test_rule_exact_overlap_share_moves_to_the_neighbour` | test_physics.py | Pass R3b: the part of a volume that the neighbouring face also reaches (optimizer.face_overlap) is a share either face may serve; F1 capped at 0.5 MW (0.4 MW under the ceiling): the overlap share goes to F2, the rest on F1 sets the level ... |
| `test_allocate_rule_on_an_exact_result` | test_physics.py | Pass R3a: the exact needs as the rule's demands. |
| `test_moved_results_shift_the_face_totals` | test_physics.py | Pass R3c (moves at plan kept): the rule serves 40 % of F1's load of volume A on F2 at a dearer cost; A's face totals follow the rule's split, its positions leave F1 for F2 in proportion of the energy F1 loses, A is marked moved (no move ... |
| `test_verdict_degraded_search_volume` | test_physics.py | Pass R3d (decision 6 of R3): a search volume held at rho_min or above with its revisit: DEGRADED; its revisit given way: NOK; a self-protection volume (P1, never shed): NOK; the mission state NOK > DEGRADED > ALERT > OK; the volumes below ... |
| `test_mission_choice_relieves_the_most_loaded_face` | test_physics.py | B: a sector moves to an alternative plan when it lowers the most loaded face of the mission, even at a higher cost of its own; no alternative better for the mission -> no change. |
| `test_couplings_feed_back_only_what_moves_a_choice` | test_physics.py | Couplings: the eclipse as the probability of a whole echo loss, the share of the common S slots, whatever its mean loss (return on 3.2 / 5.2 from step 5.4); the false-alarm cost only when the false alarms depend on the waveform (fa_mode ... |
| `test_margin_fill_one_factor_until_a_face_or_rr_min` | test_physics.py | R3: one factor raised for every search volume; the volumes of the face that reaches X stop, the others go on until their own face reaches X or their rr_min_s. |
| `test_margin_reuse_corrects_a_non_linear_resource` | test_physics.py | R4: a resource that grows faster than the revisit (here as g^2) is corrected by its secant and the filling redone: the real utilisation ends within the tolerance of X; realloc_mode NONE or PRIO_TRACK -> no search reuse. |
| `test_margin_reuse_is_the_last_power_tier` | test_physics.py | R5: the part of a search drawn by its shortened revisit is tier P5, after every search P4_n. |
| `test_load_ceiling_alert_between_ceiling_and_one` | test_physics.py | Step 5.2 P7 (V4 c): a face whose binding resource lies above the load ceiling and within 1 is flagged (safety reserve in use); above 1 it is the verdict's fault, not this alert. |
| `test_prio_track_speeds_up_the_track_cadence_only` | test_physics.py | Step 5.2 P7: PRIO_TRACK -> one factor h on every track bracket up to the load ceiling (0.1 + 0.1 h = 0.6, h = 5), the search untouched; a bracket stops at its rr_min_s; NONE / PRIO_SEARCH -> no track reuse. |
| `test_reuse_default_floors` | test_physics.py | Step 5.2 P7 (user): without rr_min_s the reuse stops at rr_min_track_s (0.1 s) for the tracks and rr_min_search_s (1 s) for the search; a period already at or below the floor is not sped up. |
| `test_reuse_bisection_on_a_step_resource` | test_physics.py | Step 5.2 P7: a resource that jumps (a step, as the simultaneous Ku beams) defeats the secant: the factors are cut back together by bisection and the result stays within the load ceiling. |
| `test_saturation_table_extra_tracks_alone` | test_physics.py | Step 5.2 P7: manageable saturation of a bracket = room up to the load ceiling / cost of one more track, the smallest over the resources; the cost comes from one probe of max(1, 10 % n) more tracks per bracket. |
| `test_track_floor_from_the_loss_chain` | test_physics.py | Step 5.2 P7 (D1): t_max = the period where the loss per update crosses p_loss_max (log-log), the factors above sat_stretch_stage only for a bracket still within it, capped by latency_max_s. |
| `test_critique_threshold_per_mode` | test_physics.py | Step 5.2 P7 (D3, D4): PRIO_SEARCH / NONE stretch every track (n too) to t_max with the search kept: N x cost x rr / t_max <= room + n x cost; PRIO_TRACK adds the room the P4_n search gives back at its rr_max first; the first task shed ... |
| `test_ku_levers_give_back_burn_through_and_confirmations` | test_physics.py | Step 5.2 P7 (Q16): P3' Ku time dropped, Ku confirmations moved to S2 (Ku freed, S2 S time taken). |
| `test_a_slower_revisit_never_meets_the_need` | test_physics.py | User, 13 November 2026: a volume's revisit is a requirement of its own (each direction looked at every rr_target_s: a target may appear inside it). |
| `test_redundancy_uses_the_plans_given` | test_physics.py | Step 5.3 P3: with the plans of a run, find_redundancies plans no sector itself (a sector without a plan meets nobody's need: no finding). |
| `test_redundancy_advice_comes_first_and_applies` | test_physics.py | Step 5.3 P3: a fully redundant volume weighing 0.3 on an S time in alert is advised first (drop), a partly redundant one is trimmed to its pieces; apply_changes drops or replaces the volume. |
| `test_overlap_takeable_within_the_neighbour_margin` | test_physics.py | Step 5.3 P3: face F1 could hand over to F2 a zone that costs F2 15 % of S time; F2 is at 74 % for a ceiling of 80 %, so 0.06 / 0.15 = 40 % of the zone is takeable, relieving F1 by 40 % of its 10 %; the ship energy (faces pro rata, not ... |
| `test_verdict_states_by_kind` | test_physics.py | Step 5.3 P1: resource OK up to the load ceiling, ALERT up to 1, NOK above; spec OK up to 1, NOK above; transient ALERT above 1; an infinite load (None) fails a resource or a spec and alerts a transient. |
| `test_verdict_ko_alert_priorities_and_limiting` | test_physics.py | Step 5.3 P1: a face in its safety reserve alerts, a tier P2 not served in full fails the mission (P2 unreachable), a revisit stretched fails its sector; the limiting resource is the highest resource load. |
| `test_verdict_on_the_frozen_missions` | test_physics.py | Step 5.3 P1: the verdict frozen with each mission is the one recomputed from its outputs, without NaN or infinity, and the mission state is the worst constraint state. |
| `test_advice_laws_alone_and_uniform` | test_physics.py | Step 5.3 P2: a face 0.4 above the ceiling (S time 1.2, ceiling 0.8), a search of share 0.6 alone keeps f = 1/3 of its load: range x f^(1/4), RR / f, RCS / f, rounded to 3 digits on the relieving side; the track bracket (0.3) cannot alone; ... |
| `test_verify_bisects_to_the_smallest_relaxation` | test_physics.py | Step 5.3 P2: a mission whose load goes as (R / 1000)^4 x 1.2 holds at the ceiling 0.8 for R <= 903.6 km; from the estimate 759 km the verification keeps the largest range that holds, within the 6 bisection steps. |
| `test_search_law_counts_the_look_spacing` | test_physics.py | Step 5.3 P2 (user, 27 October 2026): the range of a volume is the worst one, the looks that count being spaced v RR beyond it. |
| `test_verdict_grouped_by_constraint` | test_physics.py | 5.5 Q6 (user, 13 November 2026): the verdict grouped as the preparation's Diagnosis: Volumes first, then the faces, then the ship; every constraint once, each advice under its constraint, the worst first. |
| `test_track_reuse_is_the_last_power_tier` | test_physics.py | Step 5.2 P7: the energy of a sped-up track bracket beyond its updates at the period asked is tier P5. |

### Monte-Carlo verification

| Test | File | What it checks |
|---|---|---|
| `test_mc_wilson_interval` | test_physics.py | Step 5.4 G3: Wilson interval at 95 % (reference values) and its limits. |
| `test_mc_poisson_and_quantile_intervals` | test_physics.py | Step 5.4 M2: Poisson interval of a count (Byar, reference values at 95 %) and the order-statistic interval of a quantile (contains the true 95 % quantile of an exponential sample). |
| `test_mc_rows_enter_the_verdict` | test_physics.py | Step 5.4 M4 (Q1, Q2): the rows of a Monte-Carlo run go into the verdict with the source MC, their analytic value and interval; a NOK by Monte-Carlo makes the mission NOK; the model rows keep the source "model"; the run's states are the ... |
| `test_mc_load_ceiling_bisection` | test_physics.py | Step 5.4 M4 (Q3-Q5, one factor per band): the timelines hold while the latency (upper bound) and the late updates are within their limits; per band the ceiling is the band's most loaded face at the largest factor g_b that holds (bisection ... |

### Mission settings and target presentation

| Test | File | What it checks |
|---|---|---|
| `test_mission_settings_keys` | test_physics.py | A: mission and volume settings are checked and reach the criteria. |
| `test_mission_rx_sidelobe_setting` | test_physics.py | Per-sector option: default when absent, validated, kept by the CSV round trip, used by the optimiser. |
| `test_sector_alerts_of_step_1_2` | test_physics.py | Default -25 dB held everywhere (no flag); a -35 dB volume reaching large Ku scans gets the Ku flag. |
| `test_track_model_mission_keys` | test_physics.py | Sector keys of step 3.3 are checked. |
| `test_margin_reuse_mission_keys_validated` | test_physics.py | Margin reuse keys: the former auto_alloc_max, rr_min_s above the target, an unknown realloc_mode and a load ceiling above 1 are refused; valid values pass. |
| `test_search_rr_max_validated` | test_physics.py | rr_max_s below the revisit asked is refused, above it accepted; the crossing interpolation of the margin returns the crossing or None. |
| `test_track_rr_min_validated` | test_physics.py | A bracket's rr_min_s must be positive and not above its update period. |
| `test_default_sectors_and_brackets_are_valid` | test_physics.py | The default box and cap sectors (with their peak of tracks, 6.4-DI) and a default tracking bracket on a volume of the former format (no n_targets_peak: the brackets built in code) are valid. |
| `test_test_missions_are_valid` | test_physics.py | Every test mission passes the validation. |
| `test_invalid_sector_is_refused` | test_physics.py | A zero-width or empty sector, a zero closing speed, an unknown Swerling case, overlapping brackets and a bracket beyond the detection range are refused. |

### Fast estimate

| Test | File | What it checks |
|---|---|---|
| `test_fingerprints_of_the_recalibration_and_the_cost_profile` | test_physics.py | Pass R3d (M3) and option (c): the recalibration of a volume holds while its geometry and requirements stay (its name aside); its cost profile does not depend on its geometry (the attitude never recomputes it), only on its requirements and ... |
| `test_fast_estimate_always_on` | test_physics.py | Option (c), user 10 November 2026: the fast estimate's always-on has the processing at its static share (compute.static_frac x power.dbf_kw) until an exact run measures it (calib ALWAYS_ON_KEY). |
| `test_live_allocation_from_the_fast_estimate` | test_physics.py | R2: the rule on the fast estimate. |
| `test_instant_profile_prices_the_tracks_by_the_step_3_3_model` | test_physics.py | 5.5, renvoi of step 3.3 (user, 13 November 2026, Q5): the instant profile's track brackets are the exact budget's (tracking.sector_budget, at the peak): at the Ku frequency the exact run kept, they equal the frozen exact run of ... |
| `test_fast_estimate_follows_the_rx_setting` | test_physics.py | Equivalent-range scaling of the cost table: -35 dB costs more energy than the table's -25 dB. |
| `test_cost_table_matches_the_parameter_file` | test_physics.py | cost_table.json is built from the parameter file: same grid and powers (else rerun tools/gen_cost_table.py). |
| `test_diagnosis_of_the_live_estimate` | test_physics.py | 5.5 point A (user, 13 November 2026): a volume alone is served as asked, no constraint in alert; every face capped below its need: the faces' energy at the ceiling hold the volume (ALERT, limited by them), and the lever of the volume alone ... |

### Time profile along the flight plan

| Test | File | What it checks |
|---|---|---|
| `test_profile_availability_and_longest_outage` | test_physics.py | P3 (user, 10 November 2026): each instant holds until the middle of the next interval; shares of the time held / degraded / lost, the longest run of lost instants and its ratio to the revisit asked. |
| `test_profile_events_and_flags` | test_physics.py | P4, P5: a state worse than before, or a range down by more than flag_drop_db in energy, flags the instant; at most flag_max of them, the worst first; every state change is an event. |
| `test_profile_sampling_keeps_turns_and_the_time_step` | test_physics.py | P1: the journal's instants kept at least every sample_max_s, at each attitude waypoint, and when the attitude has turned by sample_turn_deg (a fake scenario turning 0.1 deg/s about Z after t = 300 s, a still orbit). |

### Real-time pointing model

| Test | File | What it checks |
|---|---|---|
| `test_rt4_live_mission_relief_rule_and_moves` | test_rt.py | RT-4 (section 10): the relief is computed live (redundancy.relief on the live plans, no code from a plan): B, wholly inside A and met there, is relieved by A; the same inputs again keep the relief computed; the moves between faces and the ... |
| `test_rt4_faces_of_matches_the_planner_formula` | test_rt.py | RT-4: a live plan's faces carry optimise_sector's figures (positions rounded to 0.1, energy per refresh = energy fraction x face power x revisit, mean power, largest scan angle of the populated bins). |
| `test_rt30_background_sky_gives_the_last_finished_result_and_its_age` | test_rt.py | [D] #30 (section 10): BackgroundSky.get waits for a volume's first result, then answers at once: fresh (age 0) while the inputs are the same, else the previous result with its age in scenario seconds while the new inputs are computed in ... |
| `test_rt31_coarse_rise_map_against_body_rise_k` | test_rt.py | [D] #31 (section 10): the coarse rise map of a large body (its disk convolved with the azimuthal-mean RX pattern by FFT, tool.display.rt.sky_coarse_step_lam_d) gives body_rise_k's rise within 0.25 dB of T_sys at every direction tried (deep ... |
| `test_rt31_coarse_sky_layer_only_for_large_bodies` | test_rt.py | [D] #31: with the coarse live sky on, a body of at least tool.display.rt.sky_coarse_body_deg gets a coarse layer, a smaller one (the Sun) keeps the exact rise; off (the default), every layer is exact. |
| `test_rt5_hot_update_with_the_plan_in_play_changes_nothing` | test_rt.py | RT-5 E1 (section 11.2 points 2, 4): a hot update with the plan in play keeps every source (same frames, no pointing appended) and leaves the looks, their ids and the detections exactly those of the engine not updated. |
| `test_rt5_hot_update_is_played_as_headless_and_equals_a_restart_in_content` | test_rt.py | RT-5 E2 / E3 (section 11.2 points 2-5, [D] #41-#43): a new plan (the margin reuse g = 2: RR / 2, Pfa / 2) adopted in place at the same instant by two engines advanced in different steps gives the same looks and detections after it (played ... |
| `test_rt5_reused_dwells_append_no_pointing` | test_rt.py | RT-5 [D] #43: the pointing table is append-only, and a dwell whose pointings are already in the table (a scan laid again with the same lattice, other dwell durations) reuses them: g = 2 then g = 1 again appends nothing the second time, and ... |
| `test_rt5_handover_gives_lost_looks_to_the_face_that_sees_them` | test_rt.py | RT-5 [D] #40 (gap A3): an inertial volume with the ship turning at 6 deg/s about Z -- the looks turned beyond their face's scan limit are handed to the face of the smallest scan angle that holds them: the schedule is the same, every look ... |
| `test_rt5_turn_code_and_background_relief` | test_rt.py | RT-5 [D] #46 (#37 option c): a relief raster brought to a turned frame is the same raster turned (identity: the code itself; a turn of 90 deg about Z moves a cell by 90 deg of azimuth); BackgroundRelief waits for its first result, then ... |
| `test_rt5_reuse_meter_spare_step` | test_rt.py | RT-5 [D] #45 (user #36): ReuseMeter.g -- one common factor for the search volumes, raised until a face's measured resource reaches the load ceiling or a volume its revisit floor, quantised down to reuse_grid_per_octave; nothing measured: ... |
| `test_rt6_a_scan_laid_again_is_turned_from_the_present_attitude` | test_rt.py | RT-6 (section 12.5, found on TEST_MOON_RV_MANOEUVRE): a volume whose scan the live plan lays again (plan["_relaid"]) has its pointings in play -- the reused ones too ([D] #43) -- turned from the attitude of the new plan, not from the one ... |
| `test_rt6_check_grid_rate_cap_and_ship_events` | test_rt.py | RT-6 (12.2 point 1, #49, #5, #50): the checks fall on a grid of scenario time of max(check_step_s, speed / rate_cap_per_s) and at the own ship's change instants; a start is checked at once; no update closer than speed / rate_cap_per_s to ... |
| `test_rt6_triggers_turn_body_period` | test_rt.py | RT-6 (12.2 point 2, 6 #1-#3): turn (the attitude turned by trigger_turn_deg), body (a surface moved by trigger_body_deg or its distance by trigger_body_dist_pct), period (update_period_s), none below; RT-PERF: sky (and load) wait ... |
| `test_rt6_player_checks_at_the_same_instants_as_headless` | test_rt.py | RT-6 (12.2 points 1, 5: played = headless): a player advanced in display steps toward targets that do not fall on the check grid, and a headless loop run to each check instant, update at the same instants of scenario time, the engine ... |
| `test_rt6_fa_by_bin_and_the_margin_reuse` | test_rt.py | RT-6 (12.2 point 8, user 13 December 2026): a live volume's false alarms per bin (play.fa_by_bin) averaged over its scan's pointings of a face are its face's false alarms per pointing (play.fa_per_pointing: the same formula); played() ... |
| `test_rt6_sky_age_is_the_staleness_and_too_old_is_waited_for` | test_rt.py | RT-6 [D] #52 and user decision #30: the age of a stale sky counts from the first get() whose inputs differed from the result's; beyond max_age_s, get() waits for the worker and returns the present result (age 0). |
| `test_rt6_unchanged_live_plan_leaves_the_engine_as_it_is` | test_rt.py | RT-6 (11.6 point 3): two live plans of the same inputs have the same signature (the scans the ScanKeeper kept are the same objects); a changed margin reuse changes it. |
| `test_rt6_ship_change_instants` | test_rt.py | RT-6 [D] #50: the own ship's commands (attitude commands after the start, impulses, burns' start and end). |
| `test_rt6_prepare_models` | test_rt.py | RT-6 [D] #48: sim/radar_run.prepare refuses an unknown model. |
| `test_rt6b_an_update_is_adopted_a_lag_after_its_request` | test_rt.py | RT-6b (13.2 points 3-5): lag = clip(speed x update_lag_wall_s, min, max) on the check grid, the floor for ship / turn; the start at once; one in flight; an urgent trigger brings the flight's adoption to its instant; the play held while it ... |
| `test_rt6b_player_and_headless_adopt_at_the_same_instants` | test_rt.py | RT-6b (13.1, played = headless): a player advanced in display steps and a headless loop request and adopt their updates at the same instants of scenario time. |
| `test_rt6b_a_prepared_hot_update_equals_one_computed_in_place` | test_rt.py | RT-6b (13.2 point 1): FastEngine.hot_update with prepare_update's result computed beforehand plays the same looks and detections as the update computing it itself. |
| `test_rt6b_a_failed_update_is_reported_and_the_plan_kept` | test_rt.py | RT-6b (13.2 point 6): a worker's exception is in the update's record, never raised; the next one starts from a fresh state. |
| `test_rt6b_background_sky_kept_while_the_volume_turned_a_little` | test_rt.py | RT-6b [D] #60: a volume turned by less than turn_reuse_deg since its result's inputs keeps that result (age 0, no job); beyond, the present inputs are asked. |
| `test_rt6b_a_slow_drift_is_not_urgent` | test_rt.py | RT-6b [D] #61: a turn since the last request at update_urgent_turn_dps or more is a manoeuvre; the orbit's drift over a long flight is not. |

### Rule-based planner

| Test | File | What it checks |
|---|---|---|
| `test_relief_false_alarms` | test_rules.py | User, 10 December 2026: a relieved volume's false alarms come from the relieving looks, out to its range. |
| `test_attitude_triggers_a_replan` | test_pointing.py | A4: the play plans again when the ship has turned by replan_attitude_deg since the plan's instant, seen in its navigation; not without navigation or below the angle; one re-plan per turn (spec 8.15). |

### Array errors and calibration

| Test | File | What it checks |
|---|---|---|
| `test_array_error_loss_replaces_the_lumped_calibration` | test_physics.py | B4: the 'calibration' loss of each band is the Ruze loss of the residual errors, TX and RX; no error, no loss. |
| `test_array_error_figures_and_checks` | test_physics.py | B5-B6: sidelobe floor well under the RX options, boresight under the angle floor; the checks fire otherwise. |

### Frames and navigation

| Test | File | What it checks |
|---|---|---|
| `test_rotations_round_trip` | test_physics.py | Quaternion to matrix to quaternion and 3-2-1 Euler angles round trip to 1e-12 on random attitudes; the matrices are rotations; a 90 deg turn about Z takes X to Y. |
| `test_rtn_and_limb_axes` | test_physics.py | RTN axes of an inclined orbit (R radial, T along track, N = R x T), limb depression acos(R / r) lower for a higher altitude band, and the six frames offered. |
| `test_velocity_frame_follows_the_velocity` | test_physics.py | The velocity frame (user, 12 November 2026): X = v exactly on an eccentric orbit (rtn's Y is off by the flight path angle), Z = the orbit normal, right-handed; a cap at phi 0, eps 0 is centred on the direction of travel whatever the ... |
| `test_limb_band_follows_the_altitude` | test_physics.py | A limb box is an eps band below the local horizontal, acos((R + h) / \|r\|) lower; ship pointed with +Z zenith. |
| `test_inertial_frame_with_identity_attitude_is_the_ship_frame` | test_physics.py | Sectors and sky in ICRF axes with the identity attitude give the ship-frame run (the Sun and Moon sectors, one frequency: the frames are tested, the full mission is in the snapshots). |
| `test_invalid_frames_are_refused` | test_physics.py | An invalid navigation (two messages, a quaternion not unit, a bad epoch, a position without velocity, no orbit plane) or frame (unknown, or rtn / limb / velocity without an orbit) is refused, by the validation with its message and by the ... |
| `test_sky_inconsistent_with_the_navigation_is_flagged` | test_physics.py | An Earth of the sky away from where the navigation puts it is flagged; the consistent test mission is not. |

### The mission-preparation tool

| Test | File | What it checks |
|---|---|---|
| `test_gui_modules_import` | test_physics.py | The modules of the graphical interface import (offscreen Qt). |
| `test_static_3d_scene_builds` | test_physics.py | Every builder of the static 3D scene runs (the GUI opens on it; a stale helper once broke the start-up). |
| `test_mission_report_page` | test_physics.py | 5.5 C (user, 13 November 2026): the mission report is one self-contained HTML page with its nine sections, every constraint of the verdict once in its table, every advice, and the parameter trace (annex on request). |

### Test bench and infrastructure

| Test | File | What it checks |
|---|---|---|
| `test_fingerprint_follows_system_values_only` | test_physics.py | The fingerprint of the parameter file changes with a system value and not with a setting of the tool (the raster resolution). |
| `test_parameter_file_entries_are_complete` | test_physics.py | Every entry of the parameter file has a valid status and a source (the tool settings excepted), and the summary counts them all. |
| `test_every_parameter_is_read_by_the_code` | test_physics.py | An entry nothing reads is a dead value (renamed or forgotten in the code). |
| `test_param_trace_records_the_readers` | test_physics.py | Step 5.6 (parameter traceability): with RADAR_PARAM_TRACE a process records each (entry, module, function) it reads, once, in <directory>/<pid>.jsonl; a module constant is read by "<module>", a call inside a function by that function; ... |
| `test_traceability_document_is_current` | test_physics.py | Step 5.6: Documentation/reference/Parameter_traceability.md carries the stamps of the values and statuses of the file; after an edit of radar_system.toml it must be generated again (python tools/gen_param_trace.py, or the next N3, which ... |
| `test_invalid_parameter_file_is_refused` | test_physics.py | A malformed parameter file (a bare value, an invalid status, a missing or unknown field, a syntax error naming the file) is refused with its message. |
| `test_missing_parameter_file_is_refused` | test_physics.py | A parameter file that does not exist is refused ('not found'). |
| `test_missing_parameter_names_the_file` | test_physics.py | Reading an entry absent from the file raises an error that names radar_system.toml. |
| `test_outputs_match_snapshot` | test_snapshots.py | The outputs of a case against its frozen snapshot, at a relative tolerance of 1e-9. |
| `test_every_test_mission_is_a_case` | test_snapshots.py | Every mission file of tests/missions is a case of the test bench, and only those. |
| `test_difference_engine` | test_snapshots.py | The comparison itself: within tolerance is equal, beyond is reported with its path. |
| `test_reference_archive_is_complete` | test_reference.py | The reference archive of the frozen version exists; a case added since has no reference and is reported, not failed. |
| `test_gap_to_reference` | test_reference.py | The outputs of a case against its archived reference (relative 1e-9); a gap is reported with the key figures that changed, never failed. |
| `test_model_follows_the_array` | test_flexibility.py | A variant of the arrays: counts and area from the file, gain and reach move as the physics says, the whole chain runs (optimiser, tracking, scheduler, verdict, fast estimate). |

### Tests not cited by the design reference

The scenario simulator (`test_sim.py`): it builds the flight and the truth, outside the radar model that the design reference describes. Any other test listed here is a check that no section cites yet.

| Test | File | What it checks |
|---|---|---|
| `test_cell_ids_and_their_positions` | test_cells.py | 256 cells A-P x 1-16 (user, 16 December 2026), 32 packs of 4 x 2 named by their first and last cell, magazine 1 = A-H. |
| `test_good_block` | test_cells.py | (no docstring) |
| `test_bad_block` | test_cells.py | (no docstring) |
| `test_a_cell_overrides_its_packs_loading` | test_cells.py | A cell of a boosted pack loaded with three stacked RVs (user, 13 December 2026: K+ or 3 x K per cell). |
| `test_rv_counting_and_summary_in_rounds` | test_cells.py | Stacked cells hold up to 4 rounds, booster cells 2 (user, 16 December 2026); left = loaded and assigned; start = the scenario's counts. |
| `test_default_loadout` | test_cells.py | User, 16 December 2026: rows 1-8 K+ (two per cell), rows 9-16 K (four per cell), every cell full. |
| `test_positions_in_the_drawn_layout` | test_cells.py | Every cell inside the panel, no overlap; packs apart more than cells, the magazines apart more than packs. |
| `test_launches_consume_the_cells_in_order` | test_cells.py | DW-4 L4 (user, 16 December 2026): each launch takes its rounds from the first loaded cells (A1, B1, ... P1, A2, ...), a cell emptied by its last round; the cells at an instant follow the launches up to it (a seek back gives them back); a ... |
| `test_panel_follows_the_cells_at_the_instant` | test_cells.py | DW-4 L8 (user, 16 December 2026): the panel shows the cells at the instant played (state_at), repainted only when they changed; back before a launch, its rounds are back. |
| `test_launch_preparation_holds_its_places` | test_cells.py | User, 16 December 2026 (P1-P8): a launch leaves sim.rv_launch.prep_delay_s after its authorisation (a live one: t_auth_s; a scripted one: t_s less the delay); meanwhile its places are in preparation (Cell.preparing, shown amber), no longer ... |
| `test_schedulers_inject_alike_and_come_back` | test_confirm.py | A task injected at a cycle gives the same events in the Python and fast schedulers; the fast scheduler advanced ahead, brought back (restore) and advanced again gives what it gave without the detour. |
| `test_true_target_confirmed_and_engines_equal` | test_confirm.py | A strong target is confirmed every time it is detected (its plot forgotten at once: every revisit confirms again), within the volume's required latency; without false alarms the fast and Python engines give the same looks, detections, ... |
| `test_false_alarms_rejected_and_play_equals_headless` | test_confirm.py | The S false alarms (many: x200) are rejected (no target there: only a Ku false alarm in the gate could confirm one, Pfa x cells); the fast engine played by 0.05 s steps gives exactly its headless run (1 s steps): the return to a cycle does ... |
| `test_known_plot_not_confirmed_again_and_merge` | test_confirm.py | E15: a target confirmed is not confirmed again at its next revisits (its detections flagged -2); E14: the detections of one face and cycle close in range and angle make one confirmation. |
| `test_confirmation_echoes_eclipsed_by_the_slots` | test_confirm.py | The confirmation looks' echoes follow the search's eclipse rule (B3): an echo returning in a common slot of its band is lost and counted; a face always deaf confirms nothing. |
| `test_launch_dialog_values_targets_and_rounds` | test_launch_dialog.py | Targets: objects, group members, the other ships' RVs (never the ownship's); default the selected body; the rounds left after every launch of the run; Apply emits the live event's (kind, t asked, item), refused beyond the rounds left; no ... |
| `test_launch_key_in_ownship_manoeuvres` | test_launch_dialog.py | DW-4 L1 (user, 16 December 2026: the key in the left column): OWNSHIP MANOEUVRES' "Launch..." enabled with the live truth, opens the dialog on the view's selection, its Apply sent as the panel's add_requested. |
| `test_launch_entry_in_a_truth_objects_right_click` | test_launch_dialog.py | DW-4 L1 (user, 16 December 2026): a truth object's right click offers "Launch RV at <object>" when the Player offers launches and the object is a launch target (never the ownship); "Define as target" only with another body selected, as ... |
| `test_loop_never_imports_the_world` | test_loop.py | 6.4-1 b (decisions I4, I5): the radar's package imports nothing of the world (truth/, sim/: the world gives it functions). |
| `test_interface_types` | test_loop.py | 6.4-1 b: a look checks its fields; an echo carries measurable quantities only (no id, no class). |
| `test_plan_select_compare_rebuild` | test_loop.py | 6.4-1 c (I1, I6, I7): the kept calculation at t_nav_s is selected (none, or the mission changed: refused with a message); the rebuilt result must equal the kept one (floats within the tolerance, "_" keys left out); the plan is cached next ... |
| `test_oracle_echoes` | test_loop.py | 6.4-1 d (I3, I5, O1, O3): a look commanded at a body gives its echo (range, range rate, zero offsets, RCS at the look's frequency and polarisation = the run's geometry at a record, for a table body (RV, FR) and a class body (SHIP)); 2 HPBW ... |
| `test_journals_and_driver` | test_loop.py | 6.4-1 e (I1, I7): the radar journal and the scoring file read back what was written (versions checked); the driver reads the work file as the preparation does, plays its mission plans or, without them, RULES LIGHT online (said), and hands ... |
| `test_plan_identity_without_diagnostics` | test_loop.py | I6 b (user, 6 December 2026): the rebuilt plan skips the operator's diagnostics; the identity check leaves out the saturation table, the redundancies, their verdict summary, the redundancy advice (the others renumbered) and the saturation ... |
| `test_look_tables_snr_within_tolerance` | test_loop.py | RMPv2 R1 b (decision C1, the user, 7 December 2026): the SNR read in the look tables (radar/loop/tables.py) at any scan angle of a bin and any range stays within tool.loop.snr_table_tol_db of the full model (montecarlo.bin_model solved at ... |
| `test_online_scheduler_equals_the_offline_rule` | test_loop.py | RMPv2 R1 c (B1): with a single face the online scheduler starts every task when the offline rule of step 4.3 does (montecarlo._greedy: priority then deadline, no preemption, recharge pauses), advanced in several steps. |
| `test_online_scheduler_common_slots_and_harmonic` | test_loop.py | RMPv2 R1 c (B3): the faces transmit a band in common slots (never overlapping, every task inside one, a slot as long as its longest task); a Ku task of a harmonic face never overlaps an S slot. |
| `test_online_scheduler_on_a_plan` | test_loop.py | RMPv2 R1 c: on a computed plan the online scheduler gives search looks (unit ship directions on their face, the plan's frequency and waveforms) and calibrations, increasing look ids, reproducible with the seed. |
| `test_online_calibrations_staggered_per_face_and_band` | test_loop.py | RMPv2 engine calibration phase (spec section 8, Q2-Q3): face k and band b release their first calibration at (k x cal_phase_face_frac + [Ku] cal_phase_ku_frac) x the interval, all distinct, then one per interval: exactly N over N ... |
| `test_oracle_draws_the_rcs_per_look` | test_loop.py | RMPv2 R1 d (C2, C3, C7, E3, E4): with a session seed the oracle draws the RCS of each echo per look: a body with a calculator table (RV -> FR) log-normal with the cell's spread, its mean power kept; a class body (SHIP, SW1/2) a Gamma power ... |
| `test_outcome_of_a_look` | test_loop.py | RMPv2 R1 e (C1, C4, C5, B3, E5, O3): the SNR of an echo on the beam axis is the look table's, minus the structure's path loss; half a TX beam width off the axis the TX gain costs about 3 dB; a strong echo is always detected, a very weak ... |
| `test_engine_played_equals_headless` | test_loop.py | RMPv2 R1 f (A1, T8): one engine for both modes: advanced by the play clock's steps (0.05 s) it gives exactly the looks, echoes and detections of the headless run (1 s steps) with the same seed; every look is answered by the oracle and ... |
| `test_fast_scheduler_equals_the_online_scheduler` | test_loop.py | RMPv2 R1 g (spec section 9): the compiled scheduler gives exactly the events (instants, durations, kinds, priorities, releases, looks with their ids and geometry), the common slots and the recharge pauses of the Python online scheduler, ... |
| `test_heat_sheds_search_then_resumes_identically` | test_loop.py | V6.56.1 (phase 2 of the cooling, user 12 December 2026): a face whose loop buffer fills sheds P5 then P4 (its tier-4 search waits), resumes under shed_resume_frac; the compiled scheduler follows the same heat and levels (same events), ... |
| `test_fast_engine_equals_the_python_engine` | test_loop.py | RMPv2 R1 g (N2, N3): without false alarms the fast engine gives exactly the Python engine's looks, echoes and detections; with them, it is the same in the played mode (0.05 s steps) and headless (1 s steps); the oracle's pre-filter on ... |
| `test_fast_engine_draws_statistically_equal` | test_loop.py | RMPv2 R1 g (N2): with false alarms the fast engine draws other values than the Python engine (its own generators), with the same laws: over 4 seeds, the false alarms and the echo detections of the two engines agree within 3 sigma ... |
| `test_oracle_look_many_equals_one_at_a_time` | test_loop.py | RMPv2 R1 g: the oracle's batch (vectorised pre-filter, then the exact look) gives exactly the echoes, the RCS draws and the scoring rows of the looks answered one at a time, on looks at the bodies, near them and far off. |
| `test_player_clock_to_engine_adapter` | test_loop.py | RMPv2 R5-min R5m-b1 (M10): the clock -> engine adapter. |
| `test_player_search_beams` | test_loop.py | RMPv2 R5-min M20: the search beams of a frame. |
| `test_player_export_to_display` | test_loop.py | Display speed point 1 (user, 12 December 2026): the engine process sends, turn by turn, the looks started in each span (each once) and what the steps added; the display's copy (ui.common.radar_layer._Mirror) gives the same beams, plots and ... |
| `test_lattice_points_brought_back_to_the_scan_limit` | test_physics.py | B1-f (V6.53.5): on cells inside a 75-deg scan limit, the lattice keeps the points of occupancy squares straddling the limit; with r_max = sin(limit) none lies beyond it, the count is unchanged, the inner points do not move and the outer ... |
| `test_no_scan_bin_beyond_the_scan_limit` | test_physics.py | V6.53.6 (TEST_MOON_RV_ATTACK S01, 8 December 2026): a sector reaching past the scan limit puts its lattice pointings, those brought back onto the limit included, in 1-deg bins inside the cone only; the 5-deg groups of the confirmation ... |
| `test_plan_positions_are_the_scan_lattice_pointings` | test_physics.py | B1 (V6.53.4): positions_table counts, per face and 1-deg scan bin, the pointings of the scan order's lattice (mean over the frame shifts) on a small sector across two faces; a second call is served by the cache with the same table; the ... |
| `test_fast_estimate_positions_are_the_plan_lattice_count` | test_physics.py | B1-e (V6.53.7): the fast estimate's search positions per face (estimate_sector_faces, and the cells' scaled weights path A uses, cost_estimate.lattice_scale) equal the plan's lattice count (positions_table on the sphere_res_deg raster) on ... |
| `test_compute_latency_bound` | test_physics.py | D (bound A, V6.58.0, user 14 December 2026): the processing latency of a search dwell never exceeds the volume's revisit period (rr_target_s); an overloaded face is flagged and its latency stays finite (was ~1e8 s). |
| `test_procb_helper_arithmetic` | test_physics.py | PROC-B decisions 1-3, 6: a stream of dwells against a share of a face's planning limits, by hand; the shares of a face in proportion to the positions; the stretch factor brings the ratio to 1. |
| `test_procb_compute_need_uses_the_helpers` | test_physics.py | PROC-B decision 7: optimizer.compute_need = a stream of the candidate's dwells (compute.dwell_cost) over the volume's positions of each face at its revisit, against its share (compute.face_compute_share); a smaller share gives a larger ... |
| `test_procb_processing_share_excludes_the_cheapest_waveform` | test_physics.py | PROC-B decision 7: the plan of every candidate uses A; A's processing exceeds the volume's share, so A is left out BEFORE the pruning (B, dominated by A, comes back) and the plan solved once more with B; the range held, no stretch. |
| `test_procb_rr_stretch_rule` | test_physics.py | PROC-B decisions 9-10: range held, revisit stretched by the factor wanted (DEGRADED "compute", the revisit obtained); beyond compute.rr_stretch_max x the revisit asked, NOK "compute" with the least costly waveform. |
| `test_procb_verdict_rows` | test_physics.py | PROC-B decision 9-10: a volume whose revisit was stretched for the compute gets the row <volume>.compute, DEGRADED with the revisit obtained, NOK beyond the stretch allowed. |
| `test_procb_realtime_choice_uses_the_shared_helpers` | test_physics.py | PROC-B decision 5: the real-time choice (radar/rt/allocate.volume_plan) runs the planner's optimizer.compute_need / plan_in_compute and compute.stretch_rule: every candidate over the share at the revisit asked, the revisit doubled holds ... |
| `test_margin_fill_tie_names_the_first_declared_constraint` | test_physics.py | V6.53.8 (user, 9 December 2026): in the margin reuse, two constraints reached together within margin.TIE_REL name the limit by the first declared (ship energy before the faces' resources), whatever the rounding (CONE_D2 of ... |
| `test_saturation_table_only_when_asked` | test_physics.py | User, 6 December 2026: the saturation table (5.2 P7) is never computed by default (more than an hour on a two-volume mission, the plan never depends on it); the mission's compute_saturation = true asks for it; the plan and the verdict's ... |
| `test_pointer_turns_an_inertial_volume_and_loses_beyond_the_face` | test_pointing.py | A1: an inertial volume's pointing seen from a ship turning about Z is the planned one turned back by the angle turned (R^T d), within 1e-6 between two slices (first-order rate correction); a ship-frame volume is not turned; A3: a pointing ... |
| `test_engines_turn_the_looks` | test_pointing.py | A1, A6: the same volume declared inertial (identity attitude at the plan: the same plan) gives, with a ship that does not turn, exactly the looks of the ship-frame volume (non-regression); with the ship turning about Z, the fast and Python ... |
| `test_pointer_exact_with_the_navigation_of_many_instants` | test_pointing.py | A1 with RadarInputs.nav_many: every look turned exactly at its own instant (no slice): an inertial volume's pointing is R(t)^T d to 1e-12; a velocity-frame volume follows the orbit's axes. |
| `test_progress_tracker` | test_progress.py | Weights from the last measured durations (P1), the bar moved by the sub-steps done and never past the end of the one running nor backwards, the label of the parts running, the durations kept for the next calculation; events written by set ... |
| `test_progress_events_of_the_exact_calculation` | test_progress.py | Task c: the exact calculation with a progress file gives the same result as without; the file holds the sector (expected, begun, its frequency batches, its plan, ended) and the mission-level passes, and the measured durations are kept (the ... |
| `test_progress_dialog_of_rmp` | test_progress.py | Task d: the dialog of the exact calculation shows the Tracker's fraction (0-1000), the elapsed time, the time left and the part running with its sub-step (offscreen). |
| `test_cancel_inside_the_mission_level_passes` | test_progress.py | P5 (user, 7 December 2026): a stop asked during a mission-level pass ends the calculation within one assembly (cancelled, no result), instead of the end of the pass; the next calculation is not affected. |
| `test_resume_with_a_volume_relieved_in_full` | test_progress.py | V6.53.8 (user, 9 December 2026, option b): a volume relieved in full (RELIEVED) has the in-mission revisit of the volumes that relieve it (the slowest of them), set by the mission totals; a calculation interrupted at any part, even inside ... |
| `test_progress_counters_inside_the_passes` | test_progress.py | P9 (user, 7 December 2026): inside a mission-level pass, the counters shown ("assembly 2 - Ku budget 3/8"); phases never measured: the bar on the pass's expected duration; measured: on their shares; a mission never computed expects the ... |
| `test_range_ambiguity_no_change_inside_the_window` | test_range_ambiguity.py | An echo within the range the look processes is judged as before, bit for bit: same SNR, same detections, same draws of the outcome's generator (with or without the model), and the model's generator untouched. |
| `test_range_ambiguity_in_dwell_fold` | test_range_ambiguity.py | A train of 4 pulses at PRI (R_ua = c PRI / 2 = 500 km), processed to 450 km: an echo at 1200 km returns two PRIs late (m = 2), plot at 200 km, in the same beam, with the integration of n - m = 2 pulses (coherent block of 4: -20 log(4 / 2) ... |
| `test_range_ambiguity_eclipse_per_pulse` | test_range_ambiguity.py | The folded echo of a train is lost when its delay modulo the PRI falls in a pulse (the confirmation looks' rule): at m R_ua + 1 km with a pulse of 20 us (3 km) it returns while the train transmits. |
| `test_range_ambiguity_offered_to_the_next_look_sidelobe` | test_range_ambiguity.py | A single pulse whose echo returns after its 500 km window (1500 km: 10 ms) is offered to the look of the same face and band listening then: apparent range c (t_rx - t_B) / 2, received in that look's RX sidelobes (far below its main lobe), ... |
| `test_greedy_allocation_matches_the_programmes_without_moves` | test_rules.py | P3: without a share two faces can serve, the progressive filling in closed form gives the levels of the linear programmes (the tiers in order, max-min within a tier, the spare to the revisits). |
| `test_rules_switch_and_overrides` | test_rules.py | The switch: a mission with global planner RULES; the sectors marked; the context flag only inside a run. |
| `test_replan_grid` | test_rules.py | P6: the re-planning instants t_nav + k x period, never t_nav itself (the kept plan), strictly after t. |
| `test_rules_plan_and_engine_swap` | test_rules.py | P2-P6 on a small mission: the rule-based plan has the exact's result format (every key of the exact's result and of its volumes), its sectors never carry the rules' mark, and a re-planning swaps the engine at the instant reached with look ... |
| `test_no_former_module_path` | test_segments.py | (no docstring) |
| `test_former_paths_resolve` | test_segments.py | A file pickled before R-1 names its classes by their former modules: they load as the new ones. |
| `test_ui_suite_paths_resolve` | test_segments.py | ui/suite renamed ui/common (user, 13 December 2026): a class pickled under ui.suite.<module> (or the former suite.<module>) loads as the one of ui.common.<module>. |
| `test_common_never_imports_an_app` | test_segments.py | ui/common/ (the parts the three apps share) never imports ui/gui/ nor an app's entry point (the rule of the former tests/test_suite.py, user 10 December 2026, kept for the shared package). |
| `test_valid_scenario_and_defaults` | test_sim.py | S1: a complete scenario is valid; the defaults come from [sim] (step, PN constant) and the format. |
| `test_invalid_scenarios_are_explained` | test_sim.py | S1: each problem gives a clear message naming the element. |
| `test_load_save_roundtrip` | test_sim.py | S1: save then load gives the normalised scenario; the mission path becomes absolute; a bad file is refused with every problem listed. |
| `test_scenario_editor_forms` | test_sim.py | S5: the editor builds, adds and removes elements and manoeuvres, switches an orbit type, keeps one form per page (no stale widgets) and writes a JSON that reads back identical. |
| `test_scenario_editor_rcs_file` | test_sim.py | Step F (F3): the form of an object and of a group offers its RCS file: the class's default (shown with its model, FR for an RV), every table of assets/truth/rcs, or the class's approximate model ("none"); the default writes no key, the ... |
| `test_scenario_editor_launches` | test_sim.py | Phase 6, E1 (E1-1, E1-3 to E1-5): the ownship and a SHIP object launch RVs from their action list ("+ launch": 1 RV at the playback time, toward the first object / the ownship, block auto for the ownship only); the targets offered are ... |
| `test_scenario_editor_launches_in_the_tree` | test_sim.py | Phase 6, E1-2: each launch is a child of its ship in the Elements tree (time, count, target by its name), following the edits without rebuilding the tree; choosing it shows its ship's form with the launch's line selected; Delete on it ... |
| `test_two_body_period_and_energy` | test_sim.py | C1-C2: without J2 a circular orbit closes after 2 pi sqrt(a^3 / mu) (RK4 at 1 s: within 1 m) and the energy holds; elements -> state gives \|r\| = a, \|v\| = sqrt(mu / a). |
| `test_j2_nodal_regression` | test_sim.py | C1: the node regresses at -3/2 n J2 (Re / p)^2 cos i (secular rate of the Earth's J2). |
| `test_impulse_and_burn_change_the_velocity` | test_sim.py | C3: an impulse adds its dv at t_s (rtn: along track); a burn adds a x duration, the step split at its edges. |
| `test_relative_state_groups_and_impact` | test_sim.py | P6, P10, P11: a relative object starts range_km from the ship along its direction, closing at v_close; a group draws its members around the reference (seeded, same draw twice); an object aimed at the Earth impacts. |
| `test_singer_statistics` | test_sim.py | C4: the drawn Singer acceleration has the class's intensity (the velocity spread grows accordingly). |
| `test_pn_intercepts_the_ship` | test_sim.py | C5: an RV closing from 300 km with a 200 m/s transverse error and PN from 200 km passes within a few metres; without guidance it misses by ~ 200 m/s x range / v_close. |
| `test_pnr_frame_and_node_preview` | test_sim.py | The manoeuvre node (user, 29 October 2026): the pnr frame (X along v, Y along r x v, Z = X x Y) and the one-body preview of an impulse and a burn, which keeps within a metre of the full propagation over 900 s. |
| `test_ship_manoeuvres` | test_sim.py | The ship takes manoeuvres as any object (user, 29 October 2026): an impulse changes its velocity from its time on (before it, the path is the free one); its pn needs a target other than itself, bounded by the class sim.ship_manoeuvre_class ... |
| `test_attitude_conventions` | test_sim.py | Axes of the user: Z roll axis, XZ the horizontal; yaw about Y (nose toward +X), pitch about X (nose up toward +Y), roll about Z (+X wing down); the orbital reference X = -R, Y = N, Z = T; prograde with roll 0 is the orbital reference on a ... |
| `test_slew_is_the_trapezoid` | test_sim.py | G1: a 60 deg slew at 10 deg/s with the ship's angular acceleration a (repointing.accel_max_dps2, 7.9 deg/s2 since 13 December 2026) lasts 60 / 10 + 10 / a from t_s, the rate stays at most rate_dps, then the attitude is held (the attitudes ... |
| `test_target_tracking_unfinished_slew_and_ship_frame_state` | test_sim.py | G1-G2: the ship turns its nose toward a target and follows it; a slew still running when the next waypoint starts is logged; a relative state in the ship frame is resolved with the ship's attitude. |
| `test_object_flies_waypoints_toward_the_ship` | test_sim.py | G2 bis: an RV flies waypoints too (its own agility since D1-Q5); aimed at "ship", its nose follows the ship. |
| `test_face_of_rule` | test_sim.py | G3: a face normal is owned by its face at theta 0; (u, v, w) rebuild the direction in the owner's frame; the sphere raster of the tool uses the same rule. |
| `test_hermite_states_between_records` | test_sim.py | G4: the cubic Hermite between the 1-s records stays within 1 m of the truth at every 0.1-s step (ship in orbit, RV under proportional navigation). |
| `test_aspect_rcs_direction_and_structure` | test_sim.py | G5-G7: an RV closing on the ship (nose on its relative velocity) is seen nose on, its RCS the class table at 0 deg plus its offset; its direction in the ship frame is the one it was placed at; the structure loss is the face's blockage ... |
| `test_rcs_truth_table` | test_sim.py | Step F (F-1 to F-4): the FR truth table (assets/truth/rcs, SER_CALCULATOR/tools/export_truth.py) holds the radar's S and Ku bands on a 0.5 deg grid; sigma(psi) is PV at psi 0, PH at 90 deg and cos^2 PV + sin^2 PH + 2 sin cos C between; ... |
| `test_geometry_reads_the_rcs_files` | test_sim.py | Step F (F-2, F-6, F-7): an RV reads its RCS from its class's file (FR) by its full attitude: nose on the ship, the RCS is the table at the nose for the angle of the transmitted field (the owner face's e_v) from its V (body Y); a roll of 90 ... |
| `test_rv_pointing_jitter_in_geometry` | test_sim.py | RV pointing jitter, J4 (user, 6 December 2026): an RV aiming at OWNSHIP no longer shows one frozen aspect: its angle off the nose oscillates (0.71 deg per axis, 1 sigma) and its RCS read in the FR table varies; the same at every run; ... |
| `test_occultation_and_shadow` | test_sim.py | G7-G8: an object on the far side of the Earth is occulted by it, a near one is not; a ship behind the Earth from the Sun is in the umbra (the whole solar disk hidden), on the Sun side it is lit. |
| `test_ephemerides_against_meeus` | test_sim.py | G8: Meeus, examples 25.a (Sun, 1992 October 13.0 TD: longitude 199.90988 deg, R 0.99766 AU) and 47.a (Moon, 1992 April 12.0 TD: longitude 133.162655 deg, latitude -3.229126 deg, distance 368409.7 km); the precession matrix is the identity ... |
| `test_navigation_without_errors_is_the_truth` | test_sim.py | N1: without errors the message at t is the truth (attitude, state), every 1 / nav_rate_hz; the angular rate is the slew's (10 deg/s cruise about the ship's Y axis). |
| `test_navigation_errors_statistics_and_latency` | test_sim.py | N2-N3: with meta.nav_errors the attitude and rate errors are white with the sigmas of [repointing], the position and velocity offsets constant over the run, the message stamped t describes t - nav_latency_s; the same seed gives the same ... |
| `test_sky_and_mission_at_t` | test_sim.py | N4-N9: the sky at t is a valid mission sky (Sun, Earth, Moon, galactic frame, the stand-off jammer at its range), the Earth's angular radius and surface Doppler of a circular orbit; the mission at t passes the mission-preparation checks ... |
| `test_radar_drift_meter` | test_sim.py | RMPv2 R5-min M18: at t_nav the world has not moved from the plan (attitude 0 deg, every face's sky gap 0 dB); later, the attitude turned is the angle between the two attitudes and a face without a look has no gap. |
| `test_journal_roundtrip_and_summary` | test_sim.py | N10-N13: a run writes the journal and the summary next to the scenario; the journal reads back the scenario, the truth (exactly), the geometry (float32) and the 100 Hz navigation; the summary agrees with the geometry. |
| `test_manoeuvre_node` | test_sim.py | The manoeuvre node (user, 29 October 2026): the impulse chosen in the box shows its node on its body's path; a handle held pulled changes the delta-v along its axis, the box shows it; a time typed in the box moves the node; the node ... |
| `test_multitracks` | test_sim.py | Multitracks (user, 29 October 2026): objects of one identity and class within MULTITRACK_PX of one another on screen are drawn as one symbol with a doubled outline, their number under it, one data box; another identity stays apart; a zoom ... |
| `test_grouping_toggle` | test_sim.py | Display option "grouping" (user, 6 December 2026): on (default), close objects of one identity and class form a multitrack; off, every object keeps its own symbol and no multitrack is formed; greyed without the symbols; each view keeps its ... |
| `test_tactical_display_mode` | test_sim.py | TAC DISP (user, 14 December 2026): VIEW-TOGGLES, TRUTH, RADAR DATA and TAC DISP three independent keys (any combination, never none; the Player starts with TAC DISP alone, tool.display.view_*_on; RADAR DATA and TAC DISP greyed until the ... |
| `test_radar_keys_at_start_and_tactical_plots` | test_sim.py | TACDISP-PLOTS (user, 14 December 2026): the radar display keys start as tool.display.radar_* say (S and Ku plots off, their datablocks on, beams and false alarms off); in TAC DISP the S and Ku plots follow their own keys, a datablock only ... |
| `test_plots_keep_the_ship_frame_of_their_instant` | test_sim.py | PLOT-FRAME (user, 14 December 2026): a plot detected before OWNSHIP turns (60 deg slew from t = 1 s) is placed with the ship's position and attitude of its own instant: in the global view its drawn point does not move as the shown time ... |
| `test_option_pairs_grey_their_second_key` | test_sim.py | OPT-PAIRS (user, 14 December 2026): RDR VLMS \| VLM DATA, S PLTS \| S DATA, KU PLTS \| KU DATA each on one line, the main key on the left; SHIP AXES \| ARR ZONES first in the SHIP section. |
| `test_view_options_common` | test_sim.py | VIEW-COMMON (user, 14 December 2026): the display options are common to the global, ship and orbital views, the three durations included (30 s at start); a change in one holds in the others; the ship axes (and the button colour) stay each ... |
| `test_tree_and_view_selection` | test_sim.py | The editor's tree and the 3D view choose the same body (user, 29 October 2026): a click on an object, on a group's member or on OWNSHIP chooses it (its group) in the tree, the view keeping the member clicked; a choice in the tree selects ... |
| `test_manoeuvre_mark_selects_everywhere` | test_sim.py | A click on a manoeuvre's mark on a path (user, 8 November 2026) chooses its body in the tree, its line in the action list and shows its node; a group's manoeuvre is marked on its first member; an appearance's mark chooses the body only. |
| `test_labels_behind_the_camera_blank` | test_sim.py | A label whose point lies behind the camera is not drawn (user, 8 November 2026: vtkLabeledDataMapper drew it mirrored onto the screen, data boxes of bodies out of sight piled up in the sky); it comes back in front. |
| `test_event_marks_follow_the_classification` | test_sim.py | The events' marks on the paths are in their body's colour (its identity) and follow a change of classification, which needs no propagation (user, 29 October 2026). |
| `test_equatorial_orbit` | test_sim.py | A new central body puts the ship on a circular orbit in its equatorial plane, at 1.5 equatorial radii. |
| `test_state_to_elements` | test_sim.py | P73: the state of elements gives them back; circular and equatorial orbits by the conventions of the docstring. |
| `test_action_list` | test_sim.py | W1-W3: the attitude waypoints and the manoeuvres read as one chronological list (time, type, parameters), the waypoints sorted by time in the scenario (the first without a slew rate); an object of class RV flies waypoints on demand (toward ... |
| `test_sim_view_offscreen` | test_sim.py | S6-S7: the view shows a propagated run in both views (Earth, Moon and Sun at their places, trajectories, objects, the linked mission's volumes; no lines of sight since 13 December 2026), centres on a body (OWNSHIP or an object) and zooms, ... |
| `test_third_body_attraction` | test_sim.py | O1-O3: the Moon and the Sun pull a low-orbit object by ~1e-6 m/s2 (tidal 2 mu r / d^3 along their line), the differential term vanishes at the centre, the gridded positions match the ephemeris within 1 m; a high orbit drifts by kilometres ... |
| `test_planets` | test_sim.py | The planets (user, 29 October 2026): JPL approximate elements within 0.2 % of the known distances at three close approaches; each one pulls the objects (sim.planets_gravity), by far less than the Sun. |
| `test_major_moons` | test_sim.py | The major moons (user, 29 October 2026): JPL mean elements; their mean longitude rates read the table's period right (Jupiter's: the mean anomaly's, the others: sidereal; Phobos, Deimos, Triton from their IAU synchronous rotation) within ... |
| `test_any_central_body` | test_sim.py | Any celestial body as the scenario's central body (user, 30 October 2026): the others pull (the Earth among them), a low orbit around Europa stays near circular under Jupiter's tide, the geometry adds the central body and its planet as ... |
| `test_box_selection_of_tracks` | test_sim.py | Box selection (user, 15 December 2026, B1-B9): the tracks drawn inside a left-drag box selected (a multitrack's symbol inside brings its members), one track as a click, several under one key with a square each and the "N TRACKS" Info; the ... |
| `test_track_trails_smoothed_and_decimated` | test_sim.py | Track trails (user, 15 December 2026, T1-T4): one point every TRAIL_STEP_S, each the centred mean of the estimates over TRAIL_SMOOTH_S (a 1 km step of the tracker spread over the window, never a jump), ended at the track's drawn place; the ... |
| `test_identity_colours_match_the_symbology` | test_sim.py | The objects' colours by classification are the identity frames' colours of the symbology. |
| `test_ship_name` | test_sim.py | The ship is named (default OWNSHIP), renamable without propagating; no object may take its name. |
| `test_no_propagation_for_non_physical_changes` | test_sim.py | A renaming, a classification (identity) or the scenario's name: no propagation; a characterisation (class), a value of the dynamics: propagation. |
| `test_geometry_seen_from_the_apertures` | test_sim.py | The ship turns about its centre of gravity: range and range rate are the apertures', 59.3 m ahead on +Z. |
| `test_lunar_interception_scenario_loads` | test_sim.py | The lunar scenario (scenarios/TEST_MOON_INTERCEPTION.json, user 29 October 2026): OWNSHIP in a low circular orbit; SHIP_1 on an orbit at 20 deg of OWNSHIP's plane, passing it near 900 s; 20 RV fired by SHIP_1 at 300 s with a 5000 m/s ... |
| `test_load_propagates_and_problems_block_play` | test_sim.py | A scenario created or opened is previewed at once whatever its size (the scenario editor's preview, user 8 November 2026), not with problems; while the validation fails Play is greyed and Space does nothing; a closing window stops the ... |
| `test_read_only_view_has_no_own_clock` | test_sim.py | Bug of 6 December 2026 (user: paused, the scenario went on in the mission preparation): the global view of the preparation (SimView read only, its playback bar hidden) has neither a Space shortcut nor a clock of its own; its instant is the ... |
| `test_window_closes_during_the_playback` | test_sim.py | No frame after the window's close: the playback's timer would draw without a render window (user, 30 October 2026). |
| `test_labels_in_double_precision` | test_sim.py | The labels' points in double precision: in single, 31 m steps at the Moon's range shook them when zoomed in. |
| `test_main_window_fits_the_screen` | test_sim.py | The main window starts at tool.display.window_size (2560 x 1440) on a screen large enough, cut to the available area in a direction that does not fit (5120 x 1440 with its task bar), maximised when neither fits (1920 x 1080); never larger ... |
| `test_shared_selection` | test_sim.py | 5.5 E1 (user, 13 November 2026, Q1-Q5): one selection for the window: a volume chosen in the preparation's list is the one of the Results (verdict tree, per-sector table) and back; a face (its load column) is the verdict's face branch; the ... |
| `test_scenario_tab_layout` | test_sim.py | R1-R6, B14: the Scenario tab: the options column (the form under the tree), the column of the information and the 3D view; the view's controls in the playback bar, the events as marks on its slider; its files, main action and status handed ... |
| `test_document_formats` | test_sim.py | Phase 6 merge, step A: the single mission file (sections mission and scenario); a mission alone (JSON, CSV) and a scenario naming its mission file open converted; saving writes the single format, read back identical. |
| `test_kept_exact_calculations` | test_sim.py | 5.7 F1 (user, 29 November 2026): every exact calculation kept with the mission. |
| `test_kept_exact_calculations_marks_on_the_profile` | test_sim.py | 5.7 F1: the Profile timeline draws a mark per kept exact calculation and a click on it gives its index (a click elsewhere still picks an instant). |
| `test_document_navigation_from_the_scenario` | test_sim.py | Step B: with a scenario, the mission computed carries the navigation of the scenario's ship at t_nav_s (its orbit state at that instant); without one, the mission as typed. |
| `test_encounter_nodes_and_closest_approach` | test_sim.py | P70: two circular orbits 20 deg apart, at one speed: nodes half a period apart, the planes' angle, and the closest approach at the same instant (at the second node, where the two bodies meet). |
| `test_affected_rows` | test_sim.py | The rows an edit touches (user, 8 November 2026): the edited body, the rows that read it (PN target, relative state, group reference), followed until none is left; an attitude aimed at a body moves no path. |
| `test_rv_launch_parameters` | test_sim.py | Phase 6, A1: [sim.rv_launch] is read and checked at load time; derived values of the flight (burn time 12.2 s, 300 m/s of DACS during the burn, 79.06 g at most, NISO layout 128 cells per block, 0.80 m gap, 17.20 m used along a 17.40 m ... |
| `test_rv_launches_format` | test_sim.py | Phase 6, B1: the "launches" of the ownship and of a SHIP object are validated and normalised; the launched RVs get ids from the launcher's stable id ("ship/RV#<k>", "<id>/RV#<k>", k over the launches in list order); any target is allowed ... |
| `test_pn_and_attitude_target_launched_rv` | test_sim.py | Phase 6 (user, 14 December 2026): a pn manoeuvre of the ship, an object or a group, and an attitude of type "target", may aim at a launched RV "<launcher>/RV#<k>" (an RV of the same side too), never at the row itself nor one of its own ... |
| `test_rv_launches_live_changes` | test_sim.py | Phase 6, B2: an edit of the launches restarts the live run at the launch time of the first RV it touches, compared RV by RV (a launch inserted before another renumbers the RVs after it); a rename of the ship changes nothing; affected_rows ... |
| `test_rv_launch_rows_and_cells` | test_sim.py | Phase 6, C1: the launched RVs are rows after every object and group member; they appear at t_s + 0.5 s per 16 (the sets in parallel); the ownship's in a cell of the block (auto: the target's side; a full block hands over to the other), at ... |
| `test_rv_launch_dispersion_ejection_speed` | test_sim.py | Launch dispersion, step 1 (user, 6 December 2026): the RVs of one enemy salvo (one launch point, one instant) leave at ejection speeds drawn around eject_speed_mps (eject_speed_sigma_mps, from the scenario seed and the RV's id: the same at ... |
| `test_rv_launch_dispersion_ejection_direction` | test_sim.py | Launch dispersion, step 2 (user, 6 December 2026): the RVs of one enemy salvo leave in directions tilted from the launch normal (eject_dir_sigma_deg per axis), their noses along them (tip-off), from the one launch point; without ... |
| `test_rv_launch_dispersion_ignition_delay` | test_sim.py | Launch dispersion, step 3 (user, 6 December 2026): each launched RV ignites after its own delay, drawn around ignition_delay_s (ignition_sigma_s, at least 10 % of the nominal), its burn its delta-v over its own motor acceleration (step 4); ... |
| `test_rv_launch_dispersion_motor_accel` | test_sim.py | Launch dispersion, step 4 (user, 6 December 2026): each launched RV's main motor has its own acceleration, drawn around motor_accel_mps2 (motor_accel_sigma_pct, not clipped), its delta-v fixed: the burn lasts motor_dv_mps / that ... |
| `test_rv_pointing_jitter_law` | test_sim.py | RV pointing jitter, J2 (user, 6 December 2026): per RV and per axis the seeker's and the attitude control's sums of sines (0.5 deg each, 1 sigma): RMS sqrt(0.5^2 + 0.5^2) deg per axis over a long time, frequencies in 0.2-2 Hz, the same at ... |
| `test_rv_launch_pitchover_and_burn` | test_sim.py | Phase 6, C3: a launched RV slews from its ejection toward the predicted intercept point within its agility (360 deg/s, 360 deg/s2), ignites 10 / 75 s after its launch, thrusts 25 g along its real nose for 12.24 s (3 km/s), its pitch-over ... |
| `test_rv_control_compiled_matches_numpy` | test_sim.py | RTT-1a (user, 14 December 2026): the launched RVs' control in one compiled call (truth/fast.rv_control_all) gives the per-RV numpy loop's run to rounding: a salvo of 4 RVs on a target at 2 g (pitch-over, PN, DACS budget emptied), positions ... |
| `test_rk4_with_held_thrust_compiled_matches_numpy` | test_sim.py | RTT-1a task 4 (user, 15 December 2026): a step with the launched RVs' motor running goes through the compiled RK4 (fast.rk4_step with the held accelerations); the same run as the numpy step (_accel) on a salvo of 4 RVs. |
| `test_rv_launch_guidance_and_dacs` | test_sim.py | Phase 6, C4: the proportional navigation of a launched RV starts at the end of its pitch-over; the DACS spends at most 1000 - 700 = 300 m/s during the burn and 1000 m/s in all; a target at constant velocity is hit (miss below 1 m), the ... |
| `test_rv_launch_truth_record` | test_sim.py | Phase 6, C5: Truth gives the record of each launched RV (point C7): launch, ignition, end of pitch-over, end of burn (None until reached), motor delta-v spent (3 km/s after burn-out), DACS spent and budget empty, miss distance = miss_km x ... |
| `test_rv_launch_numpy_equals_numba` | test_sim.py | Phase 6, C6: a scenario with launched RVs gives the same paths with the compiled kernels (sim.use_numba) and with the numpy code (the records to the bit on the desktop, the miss distances to rounding). |
| `test_rv_launch_enemy_intercepts_the_ship` | test_sim.py | Phase 6, C6: an RV launched by an enemy ship at the ownship ("ship") ejects from its 10 m point, flies its pitch-over, burn and guidance, and hits NISO's centre of gravity (miss below 1 m), its DACS within budget. |
| `test_rv_launch_live_edit_resumes_as_a_full_run` | test_sim.py | Phase 6, C6: an edit of the launches while the run goes on (a launch added later, a target changed) takes the run up from the last checkpoint before the change (sim/live.resume) and gives the same truth as a full run of the edited scenario. |
| `test_rv_launch_attitude_in_truth` | test_sim.py | Phase 6, D1 (Q1): the attitude of a launched RV (rv_m) is recorded in Truth (att_ids, att_q) from its launch; the geometry's nose (G5) is its body Z, no longer its velocity relative to the ship; a checkpoint taken up gives the same ... |
| `test_rv_launch_in_the_editor_preview` | test_sim.py | Phase 6, E1 follow-up (user, 6 December 2026, option a): the editor's preview flies the launched RVs (pitch-over, motor, DACS, guidance at fine steps up to their burn-out): a NISO salvo and an enemy RV hit as in the real computation (miss ... |
| `test_standalone_rv_attitude_thrust` | test_sim.py | Phase 6, D1 (Q2-Q4): a standalone RV without waypoints flies the attitude type thrust: it starts with its nose on its velocity relative to the ship; under a burn its nose turns onto the burn's direction (RV agility, rate never above ... |
| `test_rv_waypoints_use_the_rv_agility` | test_sim.py | Phase 6, D1 (Q5): an RV flying waypoints is bounded by the RV agility (sim.rv_launch.slew_rate_dps, slew_accel_dps2: 360 deg/s, 360 deg/s2), a SHIP by the ownship's repointing.*: a 180 deg turn asked at 300 deg/s is valid for an RV only, ... |
| `test_track_menu_classification_and_characterisation` | test_sim.py | MANUAL-CHAR (user, 14 December 2026): the TAC DISP track menu's two submenus (no window): Classification (the manual identities, then their removal) and Characterisation (the CMS's classes, the excluded ones left out, then their removal), ... |
| `test_ort_track_menu_greyed_and_info` | test_sim.py | ORT (user, 16 December 2026, O4-O6 / O9): an own RV track's menu has every entry greyed (identity, class and active tracking the system's); its Info says its class is the system's. |
| `test_fa_scale_of_a_relieved_volume` | test_sinc_corrections.py | D7: a volume relieved in full makes no false alarm of its own; one relieved in part makes those of its own planned positions per face; a volume the relief did not touch is not scaled. |
| `test_eclipse_rounded_up` | test_sinc_corrections.py | D1: the eclipse of the common S slots rounded UP on tool.cost_profile.eclipse_rho_step; 0 stays 0. |
| `test_eclipse_in_the_instant_key` | test_sinc_corrections.py | D1: an instant profile planned with an eclipse is another profile than the one without. |
| `test_state_range_rounded_down` | test_sinc_corrections.py | D6: the fast track cost shares the filter's steady state on a range rounded DOWN (prudent: larger angular errors), the look on a range rounded UP. |
| `test_stream_in_chunks_equals_propagate` | test_stream.py | RTT-1 task 1: the stream advanced 1 s at a time gives propagate()'s truth to the bit; the record covers each instant asked (t_avail >= t) and never lags it by a whole record interval after advance_to. |
| `test_stream_seek_back_then_on_equals_propagate` | test_stream.py | RTT-1 task 1: a seek back restores the last checkpoint at or before the instant (epoch bumped, the record after it dropped), the run goes on with the same bits; a seek forward advances. |
| `test_reader_on_the_former_record_after_a_seek_back` | test_stream.py | User, 15 December 2026 (the Player: "'NoneType' object has no attribute 'T'"): a reader still holding the record of before a seek back (its views, as the Player's between two growths) reads the ship's attitude at every instant it holds: ... |
| `test_dynamic_world_bodies_added_equal_the_scenario_holding_them` | test_stream.py | DW-1 (dynamic world, user 15 December 2026): bodies added during the play, rows the run did not have (an RV launch of the ownship, a ship with a Singer manoeuvre appearing from the ship's frame, a group of debris around it): the stream ... |
| `test_dynamic_world_in_shared_generations` | test_stream.py | DW-2 (dynamic world, G4): a shared record with its geometry, whose time axis grows and which takes rows added during the play: each change a new generation; a reader in another process follows it (the new ids, the whole record); the ... |
| `test_world_with_bodies_added_answers_as_the_scenario_holding_them` | test_stream.py | DW-3 (dynamic world, user 15 December 2026, played = headless): the radar's world on a stream given bodies during the play (the engine at 140 s; an RV launch at 150 s, a group of debris at 170 s) answers the radar exactly as the world of a ... |
| `test_launch_lines_cancelled_before_they_fire` | test_stream.py | DW-4 L7 (user, 16 December 2026): a launch of the ownship is a LINE (kind "launch"); taken away before it fires (REMOVE) it stays in the run cancelled: its RVs never leave, the RVs of a later launch keep their numbers, no round is taken; ... |
| `test_launch_effective_instant_as_the_manoeuvres` | test_stream.py | DW-4 L3 (user, 16 December 2026): a live launch is authorised at the effective instant a manoeuvre asked at the same time would get (le.effective_t: the first step boundary at or after both the asked instant and the engine's horizon) and ... |
| `test_other_bodies_launch_from_the_scenario_only` | test_stream.py | DW-4 L9 (user, 16 December 2026): no Player key for the other bodies' launches: a live launch is always the ownship's (appended to ship.launches, its RVs "ship/RV#k"); an enemy ship's launches are the scenario's (engine only), unchanged by ... |
| `test_warm_up_compiles_the_propagation_kernels` | test_stream.py | RTT-1 task 2: the warm-up at load goes through every kernel of the propagation, serial and parallel (no compilation left for the play); a second call does nothing. |
| `test_worker_keeps_the_lead_and_stops` | test_stream.py | RTT-1 task 3: the worker keeps the record sim.stream.lead_s ahead of the played instant (not more than one chunk beyond), follows the played instant, no lag once there, stops cleanly; run to the end through it, the truth equals ... |
| `test_geometry_block_by_block_equals_whole` | test_stream.py | RTT-1 task 4: the geometry computed for each new block of records (1 s) as the stream advances equals the geometry of the whole record computed at once (the journal's), field by field; a seek back drops the geometry after the checkpoint ... |
| `test_stream_surfaces_equal_the_whole_table` | test_stream.py | RTT-1 task 5: the surfaces table made from the stream's geometry as it grows (seek back included) gives the same rows as the table of the whole run (sim/radar_run._surfaces_at_fn) at every sample. |
| `test_read_guard_past_the_record` | test_stream.py | RTT-1 task 6: an incomplete truth (a stream's) is read up to its last record (states, attitudes) and strictly before it for a read over the step that starts there (the ship's rate); past it the readers raise TruthAhead, or bound the ... |
| `test_shared_record_read_from_another_process` | test_stream.py | RTT-1 task 7: the stream's record and geometry moved into shared memory; another process maps them and sees the same record so far (header, positions, attitudes, geometry), then the whole run; the stream gives the same truth as propagate() ... |
| `test_world_on_the_stream_answers_as_the_journal` | test_stream.py | RTT-3: the radar's world on a truth stream (sim.radar_run.StreamWorld, prepare(stream=True), no journal) answers the radar exactly as the world on the journal: navigation messages, oracle answers to looks pointed at the bodies (RCS drawn ... |
| `test_view_follows_a_live_record` | test_stream.py | RTT-4: the Player's view on the record of a stream that grows (the display's look-ahead record): shown while incomplete (the slider the scenario's length, the run not over), every frame drawn in the global and the ship view without a read ... |
| `test_live_events_keep_the_past_and_equal_the_scenario_holding_them` | test_stream.py | RTT-5a (A13 1-2, B test 5): an impulse then an attitude waypoint injected while the stream runs ahead of them: the record before each event unchanged to the bit, the run to the end the run of the scenario holding both from the start (to ... |
| `test_live_event_dropped_by_a_seek_back_or_cancelled` | test_stream.py | RTT-5a (A13 4, B11): a seek back before a live event drops it, a cancel removes one not played yet; both end on propagate() of the scenario without them (to the bit). |
| `test_live_event_checks` | test_stream.py | RTT-5a (B1, B4, B7 option c, B8): the events refused, with their reason; no bound on a burn's acceleration. |
| `test_live_manoeuvre_from_a_node_draft_edited` | test_stream.py | RTT-5a2 (N4, N5, N8): a node draft back to an event (zero vector refused), passing the checks; an event edited (cancelled, the new one added) ends on the run of the scenario holding the new one alone (to the bit). |
| `test_scenario_manoeuvres_removed_cut_short_or_replaced_live` | test_stream.py | RTT-5a3 (M4-M7, M9): the lines of the run (the scenario's own and the live ones); the scenario's burn taken away before it starts, replaced by a live impulse, cut short while under way: each run equal to the bit to the scenario written ... |
| `test_world_with_live_events_answers_as_the_scenario_holding_them` | test_stream.py | RTT-5a (A13 3, played = headless): the radar's world on a stream given two live events during the play (the engine at 140 s, the events at 150 and 170 s) answers the radar exactly as the world of a work file whose scenario holds them from ... |
| `test_capability_follows_the_users_order_and_the_worst_plausible_class` | test_threat.py | Weights in the user's order (debris = decoy < generic = ST < ship << RV); C = (1 - lam) expected + lam worst plausible (p >= p_min); probabilities normalised; an unknown class refused. |
| `test_intent_identity_order_and_behaviour_cues` | test_threat.py | Identity weights in the user's order (friendly = neutral < pending < unknown < suspect < hostile); the cues raise the intent by a noisy OR (an unknown that manoeuvres clearly: 1 - 0.5 x 0.4 = 0.8). |
| `test_opportunity_closest_approach_and_prudent_distance` | test_threat.py | t_cpa, d_cpa of the straight relative motion; d* = d_cpa - k sigma; closing O = P x U; opening rho_open x proximity of the present distance; a still object is not closing. |
| `test_score_examples_and_monotony` | test_threat.py | A hostile RV closing on the ship is in the top level, a receding debris in the bottom one; S never decreases when one factor grows; the floors keep a debris on a collision course above zero. |
| `test_overrides` | test_threat.py | Friendly / neutral capped unless on a collision course; a kill assessment lifts S; designated S = 1. |
| `test_levels_and_hysteresis` | test_threat.py | L_k for S in [k/n, (k+1)/n), S = 1 in the top level; from a previous level a track moves only when S passes the threshold by the hysteresis; a large jump moves at once. |
| `test_level_parameter_sets` | test_threat.py | DI-4b: L0 and the top level as set; between, geometric for the period, zone and accuracies, linear for the Pd; the rank in P3 is the level; a level's own section overrides its keys; a level out of range refused. |
| `test_a_level_section_overrides_its_keys` | test_threat.py | (no docstring) |
| `test_domain_of_interest_radius_is_a_mission_option` | test_threat.py | DI-3a: global.di_radius_km of the mission, else the default of [tool.mission_defaults]; checked > 0 by the mission validation. |
| `test_domain_and_cut_offs` | test_threat.py | DI-4c: dropped when it leaves the domain of interest (even protected); protected (designated or level >= protected_from_level) never cut else; cut when cost > kappa x S; cut when S < s_drop for t_drop_s; the cut order is cost / S. |
| `test_force_and_prohibit_active_tracking` | test_track.py | User, 15 December 2026: the operator forces the active tracking (Ku updates) of a TWS track whatever its level, then prohibits it (TWS kept whatever its level), then removes the choice (the rule back); applied from the next manager cycle, ... |
| `test_plots_show_the_measured_direction` | test_track.py | User 13 December 2026: a detection carries the direction the radar measured (its noise and the alignment bias), what the plot shows; never the oracle's true direction. |
| `test_manoeuvre_gate_bounded` | test_track.py | T2 (M1, D2, D3): the envelope 0.5 a_g dt^2 with a_g = 10 g: 0.49 m at 0.1 s, 49 m at 1 s, 3.8 km at 8.8 s, capped at track_gate_dt_max_s (10 s: 4.9 km) at 20 s; it adds to the Ku update's range gate. |
| `test_nis_detects_burn` | test_track.py | T3 (M2, D5): a constant-velocity target updated every second for 120 s (range 1 m, across 15 m): few false manoeuvre detections (the 99 % test: 1 % expected, at most 4 of 120 here); then a burn of 80 m/s2 along the line of sight: detected ... |
| `test_duplicate_tracks_merge_keep_older` | test_track.py | T4 (M4, D6, D7, D13): two tracks on one object: still two after 2 CMS cycles, one after 3: the older number, its classes, the younger's identity taken only because the older's is pending; the younger dropped 'merged into T0' (the journal's ... |
| `test_parallel_objects_not_merged` | test_track.py | T5 (M4, D8): two objects 400 m apart with the same velocity, each updated in Ku (range 1 m, across 15 m): two tracks for 120 CMS cycles; two uncertain tracks updated by two plots of one look (resolved by the radar) are not merged while ... |
| `test_confirmed_plot_near_track_updates_it` | test_track.py | T6 (M3, D9): a confirmed plot inside a live track's gate (2 s after its last update) updates it and opens nothing; a plot within track_split_window_s of the track's last update by another plot is not re-offered (the radar resolved two ... |
| `test_lost_track_reacquired_keeps_number` | test_track.py | D10: a lost track's prediction is kept track_gate_dt_max_s (not shown: not in the live tracks); a confirmed plot in its gate takes its number back ('re-acquired'), the CMS keeping its memory meanwhile; after the time, forgotten. |
| `test_track_held_through_8g_burn` | test_track.py | T1 (M1 + M2): a target 300 km away burning 80 m/s2 across for 10 s while its track is held at L2 in Ku (8.8 s between updates): one track, no loss, no other opening, its number kept. |
| `test_own_burn_keeps_fast_track` | test_track.py | T7 (TM-2): a track at L9 held through a 65 m/s2 own burn of 6 s: no loss. |
| `test_launch_opens_children_not_duplicates` | test_track.py | T8 (TM-3): one parent, 5 children resolved in range in one look: 6 tracks, the parent's number kept. |
| `test_no_face_direction_not_updated_no_miss` | test_track.py | Observability (user, 13 December 2026): a direction no face can point at (88.7 deg off F0, el -63.7 deg, the Player's NE0005) has no face by the planner's rule (radar.plan.optimizer.face_of, the Ku scan limit, the eps window, the structure ... |
| `test_ship_turn_keeps_track_and_velocity` | test_track.py | D12 attitude part (user, 13 December 2026): the tracks are held in inertial axes centred on the ship (each measure turned with the radar's navigation at its instant, each prediction turned back to the ship's axes at the look's instant: ... |
| `test_manual_identity_overrides_cms_and_removal_restores` | test_track.py | The operator's identity overrides the CMS's own in the threat scoring (hostile scores above the CMS's default, friendly below), the verdict flagged manual with the CMS's own kept; removed: the CMS's identity and score back; a dropped track ... |
| `test_manual_identity_on_tracks_and_merge_rule` | test_track.py | TrackManager.set_manual shows the identity at once ('M' flag in the snapshot row's "manual"); a removal shows the CMS's own; a level answer computed before a change does not undo it; a merge: the kept track keeps its manual identity, else ... |
| `test_operator_actions_journal_round_trip` | test_track.py | The operator's actions recorded with their instants: saved and loaded; a headless replay applies each at its instant, not before (the engine stopped there); a seek keeps those of instants up to its own; the radar journal (version 8, ... |
| `test_manual_class_overrides_cms_and_removal_restores` | test_track.py | The classes offered are the CMS's (the target library minus cms.class_excluded, each with a class weight); the operator's class replaces the CMS's probabilities (that class at 1.0) in the verdict and the threat score (RV scores above ... |
| `test_manual_class_on_tracks_and_merge_rule` | test_track.py | TrackManager.set_manual_class shows the class at once (class_probs {class: 1.0}, "class_manual" in the snapshot row), independent of the identity; a level answer computed before a change does not undo it; a merge: the kept track keeps its ... |
| `test_operator_actions_both_kinds_round_trip` | test_track.py | Classifications and characterisations in one log: state per kind; saved (version 2) and loaded; a version 1 file (identities only) still read; replayed headless each at its instant on its own setter; the radar journal (version 8) keeps ... |
| `test_radar_journal_version_7_still_read` | test_track.py | A version 7 radar journal (op.identity, identities only) is still read: its actions as kind "identity". |
| `test_ort_given_by_the_launch_correlation` | test_track.py | ORT (user, 16 December 2026, O1-O9, option A): a track the CMS sees first, born at most cms.ort_window_s after an ownship launch, closer than ort_range_km, opening, on the block's side, is an own RV track, at most n per launch (birth ... |
| `test_ort_in_ku_operator_refused_and_merge_ends_it` | test_track.py | ORT on the tracks: the CMS's verdict makes the track an own RV track ('own RV track' event): always in Ku, the operator's AT choice cleared and his classification, characterisation and AT refused; merged with a track that is not an ORT, ... |
| `test_ort_own_launches_from_the_scenario_run` | test_track.py | ORT: the radar's inputs give the CMS the ownship's launches made up to t (the fire control's log: instant, number, block), the cancelled ones left out (sim/radar_run.own_launches). |
| `test_track_file_round_trip_and_validation` | test_trackfile.py | (no docstring) |
| `test_sizing_class_is_the_smallest_plausible_rcs` | test_trackfile.py | (no docstring) |
| `test_virtual_volume_of_a_track` | test_trackfile.py | (no docstring) |
| `test_cost_of_a_track_grows_with_its_level` | test_trackfile.py | The same track at L6 and at the top level: a shorter period and finer accuracies cost more; a track with no face (straight below the ship) is unreachable at no computing cost. |
| `test_former_brackets_migrate_to_the_peak` | test_trackfile.py | DI-3f: a mission file with AT range brackets read as n_targets_peak (their sum) at the default peak level, the largest p_discrimination and the shortest rr_min_s kept; the derived bracket is never saved. |
| `test_peak_bracket_follows_the_level_and_the_count` | test_trackfile.py | (no docstring) |
| `test_peak_holds_only_the_remaining_reserve_with_a_track_file` | test_trackfile.py | DI-4j (user, 9 December 2026, option b): with a track file, a volume's peak holds max(0, n_targets_peak - live tracks born in it); a track cut by the admission (_cut) gives its place back; the fast estimate does the same. |
| `test_budget_with_a_track_file` | test_trackfile.py | The tracks of a track file add their loads to their faces; a track beyond the domain of interest is dropped (a track file written by the test, not a reference of the radar's performance). |
| `test_admission_order_and_lack_of_resources` | test_trackfile.py | DI-3c: protected first, then the higher level, then the lower cost / S; what the plan leaves is taken first; beyond it a protected track (or any with realloc_mode PRIO_TRACK) degrades the search, the others are cut. |
| `test_exact_slice_end_to_end` | test_trackfile.py | The slice of a track file written by the test: the plan in force, the admission, the search planned again under the tracks and the complete verdict with a row per track (test inputs, not a reference). |
| `test_track_tiers_of_the_allocation` | test_trackfile.py | (no docstring) |
| `test_fast_track_cost_follows_the_exact_one` | test_trackfile.py | The fast estimate of a track (the exact update with the T_sys of its direction and the volume's jammer, on a grid rounded up, the filter state on a range rounded down) stays at or above the exact cost of the slice and close to it; measured ... |
| `test_track_file_in_the_fast_estimate` | test_trackfile.py | The tracks of a track file in the fast estimate's allocation: the same levels, cut-offs and tiers as the exact slice; the volumes with n_targets_peak get their peak bracket. |

## B. Reference missions

The outputs of every case of the test bench, archived once in `tests/reference/V6.55.1/` and never refrozen (unlike the snapshots of `tests/snapshots/`). `tests/test_reference.py` compares the current outputs with them at a relative tolerance of 1e-09 and reports a gap without failing (`tests/.reference_diff_last.md`): a later version of the model may differ, the gap stays traced. **Test values, not radar performance.**

### model

The radar alone, without a mission: range of the long-range search waveform at 2.8 GHz on the boresight and at 70 deg of scan for the ST, RV and SHIP classes; search positions per face at 2.7, 2.8 and 2.9 GHz; environment terms with the Sun, the Moon and the Earth on the boresight of face 0; Ku look and confirmation tables.

| Key figure | Value |
|---|---|
| WF-LRS range ST @ 0 deg (km) | 8942 |
| WF-LRS range ST @ 70 deg (km) | 4976 |
| WF-LRS range RV @ 0 deg (km) | 745 |
| WF-LRS range RV @ 70 deg (km) | 414.6 |
| WF-LRS range SHIP @ 0 deg (km) | 5857 |
| WF-LRS range SHIP @ 70 deg (km) | 3259 |
| positions per face @ 2.7 GHz | 1547 |
| positions per face @ 2.8 GHz | 1664 |
| positions per face @ 2.9 GHz | 1785 |

### mission_example

The illustrative mission, ship frame, no sky, no tracking: S01 box (1000 m2, 5000 km, revisit 20 s), S02 cap (0.135 m2, 10-25 km/s, 500 km, revisit 5 s), S03 box over the sphere above -40 deg (3000 m2, 8000 km, revisit 120 s): the basic path of the search optimiser, the verdict and the detection of a redundancy (S02 detects the target of S03).

- Verdict: **OK** (OK 97, ALERT 0, DEGRADED 0, NOK 0 constraints); NOK priorities: none
- Limiting resource: processing power of F2, load 0.200 (ceiling 0.8)
- With the margin reuse: S beams of F1, load 0.805

| Key figure | Value |
|---|---|
| S01 status | OK |
| S01 RR est. (s) | 20 |
| S01 range at worst scan (km) | 6105 |
| S01 positions short of range (%) | 0 |
| S01 unscanned (%) | 0 |
| S01 sky budget T_sys S (K) | 152.8 |
| S01 blinded S (%) | 0 |
| S01 flags | 0 |
| S02 status | OK |
| S02 RR est. (s) | 5 |
| S02 range at worst scan (km) | 573 |
| S02 positions short of range (%) | 0 |
| S02 unscanned (%) | 0 |
| S02 sky budget T_sys S (K) | 151.8 |
| S02 blinded S (%) | 0 |
| S02 flags | 0 |
| S03 status | OK |
| S03 RR est. (s) | 120 |
| S03 range at worst scan (km) | 8211 |
| S03 positions short of range (%) | 0 |
| S03 unscanned (%) | 0.1 |
| S03 sky budget T_sys S (K) | 151.8 |
| S03 blinded S (%) | 0 |
| S03 flags | 0 |
| F1 energy | 0.04273 |
| F1 S time | 0.001168 |
| F1 Ku time | 0.0001693 |
| F1 load (energy) | 0.04273 |
| F2 energy | 0.0464 |
| F2 S time | 0.001633 |
| F2 Ku time | 0.0001895 |
| F2 load (energy) | 0.0464 |
| F3 energy | 0.04064 |
| F3 S time | 0.0008333 |
| F3 Ku time | 0.0001693 |
| F3 load (energy) | 0.04064 |
| F4 energy | 0.04064 |
| F4 S time | 0.0008333 |
| F4 Ku time | 0.0001693 |
| F4 load (energy) | 0.04064 |
| S01 confirmation mode | S2 |
| S02 confirmation mode | KU1+7 |
| S03 confirmation mode | KU1+7 |

### mission_example_csv

Sectors S01 and S02 of the illustrative mission read from a CSV file (box and cap): the CSV reader of the mission files.

- Verdict: **OK** (OK 90, ALERT 0, DEGRADED 0, NOK 0 constraints); NOK priorities: none
- Limiting resource: processing power of F1, load 0.200 (ceiling 0.8)
- With the margin reuse: S beams of F1, load 0.390

| Key figure | Value |
|---|---|
| S01 status | OK |
| S01 RR est. (s) | 20 |
| S01 range at worst scan (km) | 6106 |
| S01 positions short of range (%) | 0 |
| S01 unscanned (%) | 0 |
| S01 sky budget T_sys S (K) | 152.8 |
| S01 blinded S (%) | 0 |
| S01 flags | 0 |
| S02 status | OK |
| S02 RR est. (s) | 5 |
| S02 range at worst scan (km) | 574 |
| S02 positions short of range (%) | 0 |
| S02 unscanned (%) | 0 |
| S02 sky budget T_sys S (K) | 151.8 |
| S02 blinded S (%) | 0 |
| S02 flags | 0 |
| F1 energy | 0.009366 |
| F1 S time | 0.0003678 |
| F1 Ku time | 0.0001667 |
| F1 load (energy) | 0.009366 |
| F2 energy | 0.01035 |
| F2 S time | 0.0009333 |
| F2 Ku time | 0.0001872 |
| F2 load (energy) | 0.01035 |
| F3 energy | 0.008844 |
| F3 S time | 3.333e-05 |
| F3 Ku time | 0.0001667 |
| F3 load (energy) | 0.008844 |
| F4 energy | 0.008844 |
| F4 S time | 3.333e-05 |
| F4 Ku time | 0.0001667 |
| F4 load (energy) | 0.008844 |
| S01 confirmation mode | S2 |
| S02 confirmation mode | KU1+7 |

### mission_veille500

Forward 30 deg cone split per face (ST class, 1000 m2, 8000 km, revisit 120 s) and a KV search up to 75 deg of elevation (0.135 m2, 25 km/s, 500 km, revisit 20 s): a mission bound by the energy of the faces, verdict NOK on one P4 constraint.

- Verdict: **NOK** (OK 110, ALERT 0, DEGRADED 0, NOK 1 constraints); NOK priorities: P4_1
- Limiting resource: energy of F1, load 0.430 (ceiling 0.8)
- With the margin reuse: energy of F1, load 0.800

| Key figure | Value |
|---|---|
| CONE_D1 status | OK |
| CONE_D1 RR est. (s) | 120 |
| CONE_D1 range at worst scan (km) | 8464 |
| CONE_D1 positions short of range (%) | 0 |
| CONE_D1 unscanned (%) | 0 |
| CONE_D1 sky budget T_sys S (K) | 152.8 |
| CONE_D1 blinded S (%) | 0 |
| CONE_D1 flags | 0 |
| CONE_D2 status | OK |
| CONE_D2 RR est. (s) | 120 |
| CONE_D2 range at worst scan (km) | 8464 |
| CONE_D2 positions short of range (%) | 0 |
| CONE_D2 unscanned (%) | 0 |
| CONE_D2 sky budget T_sys S (K) | 152.8 |
| CONE_D2 blinded S (%) | 0 |
| CONE_D2 flags | 0 |
| CONE_D3 status | OK |
| CONE_D3 RR est. (s) | 120 |
| CONE_D3 range at worst scan (km) | 8464 |
| CONE_D3 positions short of range (%) | 0 |
| CONE_D3 unscanned (%) | 0 |
| CONE_D3 sky budget T_sys S (K) | 152.8 |
| CONE_D3 blinded S (%) | 0 |
| CONE_D3 flags | 0 |
| CONE_D4 status | OK |
| CONE_D4 RR est. (s) | 120 |
| CONE_D4 range at worst scan (km) | 8464 |
| CONE_D4 positions short of range (%) | 0 |
| CONE_D4 unscanned (%) | 0 |
| CONE_D4 sky budget T_sys S (K) | 152.8 |
| CONE_D4 blinded S (%) | 0 |
| CONE_D4 flags | 0 |
| VEILLE_KV status | OK |
| VEILLE_KV RR est. (s) | 20 |
| VEILLE_KV range at worst scan (km) | 446 |
| VEILLE_KV positions short of range (%) | 1.3 |
| VEILLE_KV unscanned (%) | 14.4 |
| VEILLE_KV sky budget T_sys S (K) | 152.3 |
| VEILLE_KV blinded S (%) | 0 |
| VEILLE_KV flags | 2 |
| F1 energy | 0.4301 |
| F1 S time | 0.06053 |
| F1 Ku time | 0.0002187 |
| F1 load (energy) | 0.4301 |
| F2 energy | 0.4301 |
| F2 S time | 0.06053 |
| F2 Ku time | 0.0002187 |
| F2 load (energy) | 0.4301 |
| F3 energy | 0.4301 |
| F3 S time | 0.06053 |
| F3 Ku time | 0.0002187 |
| F3 load (energy) | 0.4301 |
| F4 energy | 0.4301 |
| F4 S time | 0.06053 |
| F4 Ku time | 0.0002187 |
| F4 load (energy) | 0.4301 |
| CONE_D1 confirmation mode | KU1+7 |
| CONE_D2 confirmation mode | KU1+7 |
| CONE_D3 confirmation mode | KU1+7 |
| CONE_D4 confirmation mode | KU1+7 |
| VEILLE_KV confirmation mode | KU1+7 |

### mission_redundancy_demo

Ten sectors in pairs (A / B: trimmed, edge, short and long revisit, fine grid, self-protection at 20 km): the redundancy search, its advice and the overlap between faces.

- Verdict: **OK** (OK 142, ALERT 0, DEGRADED 0, NOK 0 constraints); NOK priorities: none
- Limiting resource: S beams of F3, load 0.335 (ceiling 0.8)
- With the margin reuse: S beams of F4, load 0.669

| Key figure | Value |
|---|---|
| A1_TRIM status | OK |
| A1_TRIM RR est. (s) | 10 |
| A1_TRIM range at worst scan (km) | 2070 |
| A1_TRIM positions short of range (%) | 0 |
| A1_TRIM unscanned (%) | 0 |
| A1_TRIM sky budget T_sys S (K) | 152.3 |
| A1_TRIM blinded S (%) | 0 |
| A1_TRIM flags | 0 |
| B1_TRIM status | OK |
| B1_TRIM RR est. (s) | 10 |
| B1_TRIM range at worst scan (km) | 2066 |
| B1_TRIM positions short of range (%) | 0 |
| B1_TRIM unscanned (%) | 0 |
| B1_TRIM sky budget T_sys S (K) | 152.3 |
| B1_TRIM blinded S (%) | 0 |
| B1_TRIM flags | 0 |
| A2_VEILLE status | OK |
| A2_VEILLE RR est. (s) | 300 |
| A2_VEILLE range at worst scan (km) | 3178 |
| A2_VEILLE positions short of range (%) | 0 |
| A2_VEILLE unscanned (%) | 0 |
| A2_VEILLE sky budget T_sys S (K) | 152.3 |
| A2_VEILLE blinded S (%) | 0 |
| A2_VEILLE flags | 0 |
| B2_AUTOPROT status | OK |
| B2_AUTOPROT RR est. (s) | 0.2 |
| B2_AUTOPROT range at worst scan (km) | 298 |
| B2_AUTOPROT positions short of range (%) | 0 |
| B2_AUTOPROT unscanned (%) | 0 |
| B2_AUTOPROT sky budget T_sys S (K) | 152.8 |
| B2_AUTOPROT blinded S (%) | 0 |
| B2_AUTOPROT flags | 1 |
| A3_HIBAND status | OK |
| A3_HIBAND RR est. (s) | 10 |
| A3_HIBAND range at worst scan (km) | 3405 |
| A3_HIBAND positions short of range (%) | 0 |
| A3_HIBAND unscanned (%) | 15 |
| A3_HIBAND sky budget T_sys S (K) | 151.7 |
| A3_HIBAND blinded S (%) | 0 |
| A3_HIBAND flags | 1 |
| B3_EDGE status | OK |
| B3_EDGE RR est. (s) | 10 |
| B3_EDGE range at worst scan (km) | 2182 |
| B3_EDGE positions short of range (%) | 0 |
| B3_EDGE unscanned (%) | 0 |
| B3_EDGE sky budget T_sys S (K) | 152.8 |
| B3_EDGE blinded S (%) | 0 |
| B3_EDGE flags | 0 |
| A4_SEARCH status | OK |
| A4_SEARCH RR est. (s) | 10 |
| A4_SEARCH range at worst scan (km) | 2143 |
| A4_SEARCH positions short of range (%) | 0 |
| A4_SEARCH unscanned (%) | 0 |
| A4_SEARCH sky budget T_sys S (K) | 152.3 |
| A4_SEARCH blinded S (%) | 0 |
| A4_SEARCH flags | 0 |
| B4_FINE status | OK |
| B4_FINE RR est. (s) | 10 |
| B4_FINE range at worst scan (km) | 2261 |
| B4_FINE positions short of range (%) | 0 |
| B4_FINE unscanned (%) | 0 |
| B4_FINE sky budget T_sys S (K) | 152.3 |
| B4_FINE blinded S (%) | 0 |
| B4_FINE flags | 1 |
| A5_SHORT status | OK |
| A5_SHORT RR est. (s) | 5 |
| A5_SHORT range at worst scan (km) | 536 |
| A5_SHORT positions short of range (%) | 0 |
| A5_SHORT unscanned (%) | 0 |
| A5_SHORT sky budget T_sys S (K) | 152.3 |
| A5_SHORT blinded S (%) | 0 |
| A5_SHORT flags | 0 |
| B5_LONG status | RELIEVED |
| F1 energy | 0.04929 |
| F1 S time | 0.002079 |
| F1 Ku time | 0.0002172 |
| F1 load (energy) | 0.04929 |
| F2 energy | 0.03538 |
| F2 S time | 3.333e-05 |
| F2 Ku time | 0.0001667 |
| F2 load (energy) | 0.03538 |
| F3 energy | 0.03543 |
| F3 S time | 3.643e-05 |
| F3 Ku time | 0.0001667 |
| F3 load (energy) | 0.03543 |
| F4 energy | 0.03885 |
| F4 S time | 0.0005811 |
| F4 Ku time | 0.0001668 |
| F4 load (energy) | 0.03885 |
| A1_TRIM confirmation mode | S2 |
| B1_TRIM confirmation mode | S2 |
| A2_VEILLE confirmation mode | KU1+7 |
| B2_AUTOPROT confirmation mode | S2 |
| A3_HIBAND confirmation mode | KU1+7 |
| B3_EDGE confirmation mode | S2 |
| A4_SEARCH confirmation mode | S2 |
| B4_FINE confirmation mode | S2 |
| A5_SHORT confirmation mode | S2 |
| B5_LONG confirmation mode | KU1+7 |

### mission_synthetic_mix

A forward cap (1000 m2, 6000 km, revisit 120 s), a KV box with a tracking bracket (0.135 m2, 25 km/s, 500 km, revisit 20 s) and a ship-class box confirmed in KU7 (3000 m2, 3000 km, revisit 60 s): search, Ku confirmation and tracking budgets together.

- Verdict: **OK** (OK 100, ALERT 0, DEGRADED 0, NOK 0 constraints); NOK priorities: none
- Limiting resource: S beams of F3, load 0.302 (ceiling 0.8)
- With the margin reuse: energy of F1, load 0.800

| Key figure | Value |
|---|---|
| FWD status | OK |
| FWD RR est. (s) | 120 |
| FWD range at worst scan (km) | 6494 |
| FWD positions short of range (%) | 0 |
| FWD unscanned (%) | 0 |
| FWD sky budget T_sys S (K) | 152.8 |
| FWD blinded S (%) | 0 |
| FWD flags | 0 |
| KV status | OK |
| KV RR est. (s) | 20 |
| KV range at worst scan (km) | 521 |
| KV positions short of range (%) | 0 |
| KV unscanned (%) | 0 |
| KV sky budget T_sys S (K) | 152.3 |
| KV blinded S (%) | 0 |
| KV flags | 0 |
| SHIPW status | OK |
| SHIPW RR est. (s) | 60 |
| SHIPW range at worst scan (km) | 3059 |
| SHIPW positions short of range (%) | 0 |
| SHIPW unscanned (%) | 0 |
| SHIPW sky budget T_sys S (K) | 152.3 |
| SHIPW blinded S (%) | 0 |
| SHIPW flags | 0 |
| F1 energy | 0.2139 |
| F1 S time | 0.02743 |
| F1 Ku time | 0.0001755 |
| F1 load (energy) | 0.2139 |
| F2 energy | 0.1782 |
| F2 S time | 0.02193 |
| F2 Ku time | 0.0001721 |
| F2 load (energy) | 0.1782 |
| F3 energy | 0.03553 |
| F3 S time | 3.333e-05 |
| F3 Ku time | 0.0001681 |
| F3 load (energy) | 0.03553 |
| F4 energy | 0.07222 |
| F4 S time | 0.005633 |
| F4 Ku time | 0.0001703 |
| F4 load (energy) | 0.07222 |
| FWD confirmation mode | KU1+7 |
| KV confirmation mode | KU1+7 |
| SHIPW confirmation mode | KU7 |

### mission_sky_demo

A sky in the ship frame: the Sun inside sector SUN, the Earth limb in sector EARTH, the Moon in sector MOON with Ku tracking, a galactic frame: sky noise, blinding and T_sys budgets of the volumes.

- Verdict: **NOK** (OK 97, ALERT 1, DEGRADED 0, NOK 1 constraints); NOK priorities: P2
- Limiting resource: processing power of F3, load 0.200 (ceiling 0.8)
- With the margin reuse: energy of F3, load 0.800

| Key figure | Value |
|---|---|
| SUN status | OK |
| SUN RR est. (s) | 20 |
| SUN range at worst scan (km) | 1598 |
| SUN positions short of range (%) | 0 |
| SUN unscanned (%) | 0 |
| SUN sky budget T_sys S (K) | 374.5 |
| SUN blinded S (%) | 0.9802 |
| SUN flags | 2 |
| EARTH status | OK |
| EARTH RR est. (s) | 20 |
| EARTH range at worst scan (km) | 2010 |
| EARTH positions short of range (%) | 0.5 |
| EARTH unscanned (%) | 0.9 |
| EARTH sky budget T_sys S (K) | 254.9 |
| EARTH blinded S (%) | 15.6 |
| EARTH flags | 6 |
| MOON status | OK |
| MOON RR est. (s) | 10 |
| MOON range at worst scan (km) | 3052 |
| MOON positions short of range (%) | 0 |
| MOON unscanned (%) | 0 |
| MOON sky budget T_sys S (K) | 154.6 |
| MOON blinded S (%) | 0 |
| MOON flags | 1 |
| F1 energy | 0.04453 |
| F1 S time | 0.001333 |
| F1 Ku time | 0.0002416 |
| F1 load (energy) | 0.04453 |
| F2 energy | 0.05116 |
| F2 S time | 0.001533 |
| F2 Ku time | 0.0008788 |
| F2 load (energy) | 0.05116 |
| F3 energy | 0.1591 |
| F3 S time | 0.01903 |
| F3 Ku time | 0.0001667 |
| F3 load (energy) | 0.1591 |
| F4 energy | 0.07993 |
| F4 S time | 0.006833 |
| F4 Ku time | 0.0001667 |
| F4 load (energy) | 0.07993 |
| SUN confirmation mode | KU1+7 |
| EARTH confirmation mode | - |
| MOON confirmation mode | KU1+7 |

### mission_target_library

One sector per class of the target library (RV, RV retro, SHIP, DEBRIS, DECOY): RCS, fluctuation, coherence time and discrimination taken from the library.

- Verdict: **NOK** (OK 108, ALERT 7, DEGRADED 0, NOK 9 constraints); NOK priorities: P4_1
- Limiting resource: energy of F3, load 0.833 (ceiling 0.8)
- With the margin reuse: energy of F3, load 0.833

| Key figure | Value |
|---|---|
| T_RV status | OK |
| T_RV RR est. (s) | 30.86 |
| T_RV range at worst scan (km) | 166 |
| T_RV positions short of range (%) | 100 |
| T_RV unscanned (%) | 0 |
| T_RV sky budget T_sys S (K) | 152.8 |
| T_RV blinded S (%) | 0 |
| T_RV flags | 1 |
| T_RV_RETRO status | OK |
| T_RV_RETRO RR est. (s) | 34.22 |
| T_RV_RETRO range at worst scan (km) | 370 |
| T_RV_RETRO positions short of range (%) | 100 |
| T_RV_RETRO unscanned (%) | 0 |
| T_RV_RETRO sky budget T_sys S (K) | 152.8 |
| T_RV_RETRO blinded S (%) | 0 |
| T_RV_RETRO flags | 1 |
| T_SHIP status | OK |
| T_SHIP RR est. (s) | 265.1 |
| T_SHIP range at worst scan (km) | 6731 |
| T_SHIP positions short of range (%) | 0 |
| T_SHIP unscanned (%) | 0 |
| T_SHIP sky budget T_sys S (K) | 152.8 |
| T_SHIP blinded S (%) | 0 |
| T_SHIP flags | 0 |
| T_DEBRIS status | OK |
| T_DEBRIS RR est. (s) | 34.22 |
| T_DEBRIS range at worst scan (km) | 77 |
| T_DEBRIS positions short of range (%) | 100 |
| T_DEBRIS unscanned (%) | 0 |
| T_DEBRIS sky budget T_sys S (K) | 152.8 |
| T_DEBRIS blinded S (%) | 0 |
| T_DEBRIS flags | 1 |
| T_DECOY status | OK |
| T_DECOY RR est. (s) | 34.22 |
| T_DECOY range at worst scan (km) | 383 |
| T_DECOY positions short of range (%) | 100 |
| T_DECOY unscanned (%) | 0 |
| T_DECOY sky budget T_sys S (K) | 152.8 |
| T_DECOY blinded S (%) | 0 |
| T_DECOY flags | 1 |
| F1 energy | 0.8001 |
| F1 S time | 0.1172 |
| F1 Ku time | 0.0003179 |
| F1 load (energy) | 0.8001 |
| F2 energy | 0.3626 |
| F2 S time | 0.04993 |
| F2 Ku time | 0.0004323 |
| F2 load (energy) | 0.3626 |
| F3 energy | 0.8335 |
| F3 S time | 0.1222 |
| F3 Ku time | 0.0004903 |
| F3 load (energy) | 0.8335 |
| F4 energy | 0.4893 |
| F4 S time | 0.06963 |
| F4 Ku time | 0.0003121 |
| F4 load (energy) | 0.4893 |
| T_RV confirmation mode | KU1+7 |
| T_RV_RETRO confirmation mode | KU1+7 |
| T_SHIP confirmation mode | KU1+7 |
| T_DEBRIS confirmation mode | KU1+7 |
| T_DECOY confirmation mode | KU1+7 |

### mission_environment

An Earth cap at 21000 km (ship class, surface shadow and clutter, ionosphere: 50 TECU, 20000 nT), an RV with a self-protection jammer at 500 km, a 10 m2 volume under stand-off jamming at 3000 km: environment terms, jammers and burn-through.

- Verdict: **NOK** (OK 92, ALERT 0, DEGRADED 0, NOK 3 constraints); NOK priorities: P2, P4_1
- Limiting resource: energy of F2, load 0.346 (ceiling 0.8)
- With the margin reuse: energy of F2, load 0.800

| Key figure | Value |
|---|---|
| E_EARTH status | OK |
| E_EARTH RR est. (s) | 120 |
| E_EARTH range at worst scan (km) | 18131 |
| E_EARTH positions short of range (%) | 18.5 |
| E_EARTH unscanned (%) | 5.7 |
| E_EARTH sky budget T_sys S (K) | 440.6 |
| E_EARTH blinded S (%) | 10.64 |
| E_EARTH flags | 6 |
| E_RV_SPJ status | OK |
| E_RV_SPJ RR est. (s) | 20 |
| E_RV_SPJ range at worst scan (km) | 507 |
| E_RV_SPJ positions short of range (%) | 0 |
| E_RV_SPJ unscanned (%) | 0 |
| E_RV_SPJ sky budget T_sys S (K) | 152 |
| E_RV_SPJ blinded S (%) | 0 |
| E_RV_SPJ flags | 2 |
| E_JAMMED status | OK |
| E_JAMMED RR est. (s) | 60 |
| E_JAMMED range at worst scan (km) | 3002 |
| E_JAMMED positions short of range (%) | 0 |
| E_JAMMED unscanned (%) | 0 |
| E_JAMMED sky budget T_sys S (K) | 154.7 |
| E_JAMMED blinded S (%) | 0.371 |
| E_JAMMED flags | 2 |
| F1 energy | 0.2125 |
| F1 S time | 0.02723 |
| F1 Ku time | 0.0001684 |
| F1 load (energy) | 0.2125 |
| F2 energy | 0.3458 |
| F2 S time | 0.04773 |
| F2 Ku time | 0.0001667 |
| F2 load (energy) | 0.3458 |
| F3 energy | 0.08438 |
| F3 S time | 0.007533 |
| F3 Ku time | 0.0001841 |
| F3 load (energy) | 0.08438 |
| F4 energy | 0.1049 |
| F4 S time | 0.01063 |
| F4 Ku time | 0.0001915 |
| F4 load (energy) | 0.1049 |
| E_EARTH confirmation mode | - |
| E_RV_SPJ confirmation mode | - |
| E_JAMMED confirmation mode | KU1+7 |

### mission_frames

Low Earth orbit at 400 km, 51.6 deg, ship pointed to the nadir; one sector per frame (ship, inertial, RTN, limb, an inertial axis) with an inertial sky consistent with the navigation: the frames of the volumes.

- Verdict: **OK** (OK 121, ALERT 0, DEGRADED 0, NOK 0 constraints); NOK priorities: none
- Limiting resource: energy of F4, load 0.319 (ceiling 0.8)
- With the margin reuse: energy of F4, load 0.800

| Key figure | Value |
|---|---|
| PROT status | OK |
| PROT RR est. (s) | 20 |
| PROT range at worst scan (km) | 338 |
| PROT positions short of range (%) | 0 |
| PROT unscanned (%) | 0 |
| PROT sky budget T_sys S (K) | 436.6 |
| PROT blinded S (%) | 0 |
| PROT flags | 1 |
| DEEP status | OK |
| DEEP RR est. (s) | 20 |
| DEEP range at worst scan (km) | 3167 |
| DEEP positions short of range (%) | 0 |
| DEEP unscanned (%) | 0 |
| DEEP sky budget T_sys S (K) | 390.8 |
| DEEP blinded S (%) | 2.671 |
| DEEP flags | 5 |
| ORBIT status | OK |
| ORBIT RR est. (s) | 20 |
| ORBIT range at worst scan (km) | 2032 |
| ORBIT positions short of range (%) | 0 |
| ORBIT unscanned (%) | 0 |
| ORBIT sky budget T_sys S (K) | 147.8 |
| ORBIT blinded S (%) | 0 |
| ORBIT flags | 0 |
| HORIZON status | OK |
| HORIZON RR est. (s) | 20 |
| HORIZON range at worst scan (km) | 2164 |
| HORIZON positions short of range (%) | 0 |
| HORIZON unscanned (%) | 0 |
| HORIZON sky budget T_sys S (K) | 148.5 |
| HORIZON blinded S (%) | 0 |
| HORIZON flags | 0 |
| AXIS status | OK |
| AXIS RR est. (s) | 20 |
| AXIS range at worst scan (km) | 2060 |
| AXIS positions short of range (%) | 0 |
| AXIS unscanned (%) | 0 |
| AXIS sky budget T_sys S (K) | 146.2 |
| AXIS blinded S (%) | 0 |
| AXIS flags | 0 |
| F1 energy | 0.05727 |
| F1 S time | 0.002433 |
| F1 Ku time | 0.0009397 |
| F1 load (energy) | 0.05727 |
| F2 energy | 0.06143 |
| F2 S time | 0.003233 |
| F2 Ku time | 0.0008445 |
| F2 load (energy) | 0.06143 |
| F3 energy | 0.05433 |
| F3 S time | 0.002133 |
| F3 Ku time | 0.0008198 |
| F3 load (energy) | 0.05433 |
| F4 energy | 0.3191 |
| F4 S time | 0.03443 |
| F4 Ku time | 0.008048 |
| F4 load (energy) | 0.3191 |
| PROT confirmation mode | KU1+7 |
| DEEP confirmation mode | KU1+7 |
| ORBIT confirmation mode | KU1+7 |
| HORIZON confirmation mode | KU1+7 |
| AXIS confirmation mode | KU1+7 |
