---
name: ser-calculator
description: "SER_CALCULATOR tool (RCS from the 3D satellite models): framing validated 30 Nov 2026, steps S0-S5, open questions"
metadata:
  node_type: memory
  type: project
  originSessionId: ad14afc1-38be-405a-a767-5060887f1763
  modified: 2026-11-30T18:53:52.657Z
---

RADARv6/SER_CALCULATOR: standalone Python tool computing the RCS of the satellite models (object names renamed RV -> satellite, 30 Nov 2026) (models/FR, FR_B, US, US_B .obj,
Blender, Y-up) to replace the hand-set values of targets.RV in app/radar_system.toml. It PROPOSES values (TOML block),
never writes radar_system.toml itself. Framing validated as a whole by the user on 30 Nov 2026 ("Tout validé").

## FIDELITY REVIEW OF THE RF MODEL (3 Dec 2026, asked by the user)

Validated against exact solutions / closed forms: MoM vs Mie +0.08 dB; single bounce PO (plate, sphere, cylinder)
<= 0.4 dB; SBR dihedral / trihedral <= 0.43 dB; cylinder D25 vs PO closed form 0.1-0.6 dB; square plate off-specular
PO + edges vs MoM median 0.6-1.4 dB (4 bands); edge-lobe peak 1.5-1.8 dB LOW vs MoM (diamond); materials (plates,
transmission) <= 0.01 dB vs transmission-line forms; GPU vs CPU 6e-4 of the peak. The core (facets, bounces, edge
peaks) is sound.

Known errors, by impact on what the radar will see:
1. Narrow peaks missed by the angular grid: peaks 10-17 dB low (F-117A leading edges, Ku bottom specular). Priority
   issue below, options A / B to decide.
2. Edge / surface traveling waves missing: 12-20 dB low near the diamond tips; quiet-sector medians of stealth shapes
   too low (F-117A mostly). Work in progress (section "Traveling waves" below).
3. Edge-lobe flanks and nulls: 7-21 dB in the nulls, nulls placed off (edge model off the edge normal). Peaks pass;
   criterion "lobe core <= 2 dB" recommended, not decided.
4. Spurious VV at exact grazing on zero-thickness sheets: -16 to -47 dBsm where the truth is 0 (hard Keller term
   of the edges seen across the plate, phi = 0); thin panels cut edge-on by the grid. To fix with the traveling waves.
5. Corners: present through the truncated edge integrals, without the Sikta |F| <= 1 factor (so up to ~5 dB high
   by that heuristic; the MoM is far higher anyway, point 2). Dropped.
6. HV != VH off-specular (3-11 % of the peak amplitude, PO after GO bounces): averaged (user's choice).

Assumed approximations: edges Keller - PO integrated over 2 lambda pieces (approximate off the edge normal;
Michaeli equivalent currents would be the natural upgrade), one visibility ray per piece; concave edges, cracks,
edges of > 2 faces left out; double diffraction hard pol only, pairs < 1 lambda left out. 3 bounces max, PO at every
hit. Rays 20 / lambda S, 10 C / X / Ku, NO convergence run in Ku. Materials: non-metal edges weighted by w at normal
incidence (no Maliuzhinets impedance wedge); lateral shift through slabs neglected; most material values status D
(not validated one by one), ram_generic (99.4 % of the F-117A) included. Valid 2-18 GHz (below: small parts
resonant); tables = mean RCS per frequency slice, coherent detail (~7 MHz on 20 m) not followed. F-117A: original
slight twist kept (up to ~1 deg within a quad, can split a Ku specular), mirror imposed (0.40 % of the area beyond
1 mm). Creeping waves absent (small above ka ~ 10, not checked on the small satellite parts).

Not covered by the validation: MoM only on small plates (3-5 lambda) and a sphere; no complex body vs MoM, no
measurement comparison; EMCC benchmarks (ogive, NASA almond) recommended in revue_SER_satellites.md not done; no
reliable public RCS for the F-117A (its fidelity rests on that of each mechanism).

Open work: (1) narrow peaks A / B / mix, thresholds, code; (2) traveling waves (below); (3) edge-lobe criterion;
(4) material values one by one, ram_generic first; (5) later: Ku ray convergence, impedance wedge for non-metal
edges, Michaeli currents off the edge normal, truth-table integration.
Summary: reliable on the dominant mechanisms; weak at both ends of the dynamic range (narrow peaks too low, quiet
sectors of stealth shapes too low), the two works in progress.

## Traveling waves (framing validated by the user, 3 Dec 2026, points 1-9)

Scope: (a) edge waves along straight edges, (b) surface traveling waves on flat macro faces; (c) creeping waves left
out. Closed forms with one coefficient C (reflection gamma) per mechanism, fitted on the 67.5 deg diamond, judged on a
second shape (45 deg diamond + triangular plate, MoM ~1.5 h, run by the user). One round trip; both ends seen from the
radar; materials: conductor no attenuation, coated / RAM weight w at both ends plus an attenuation in dB / lambda (new
library field, values proposed one by one, status D); criteria: tips zone median <= 6 dB, edge lobes <= 2 dB and
square plates unchanged, same on the second shape; spurious grazing VV fixed in the same work; switch
physics.traveling_waves, field Stw_<band> apart. Phase velocity nu = 1 for conductors (an edge wave on a knife edge
runs at c; a fitted nu != 1 on the PEC diamond would only absorb another model error); nu < 1 only as a property of
coated materials.
Form (derived, gives Peters' lobe at 49.35 sqrt(lambda / L) deg): per edge, launched at the end nearer the radar,
reflected at the far end, radiating back: S_tw = C sin(th) exp(j k u.(Pf + Pr)) exp(-j k L)
(1 - exp(-j k L (1 - cos th))) / (j k (1 - cos th)) (q.b_s)(p.b_s), th = angle between u and the edge.
Scratch checks (numpy, diamond in-plane HH, MoM values from checks.md; the MoM cache is on the other PC), median gap
in the tips zone (+-20 deg) / max gap in the edge lobes (+-2.5 deg), one C fitted on S (|C| 0.176, phase -69 deg):
engine 20.2 / 1.65 (S), 19.6 / 1.79 (C), 15.8 / 1.67 (X, Ku); + edge wave 1.2 / 1.51, 3.1 / 3.50, 3.8 / 4.38, 3.8 /
4.38; whole-cut median ~12 -> ~3 dB. The edge lobes fail in C / X / Ku; a taper of the term inside its own edge lobe
changes nothing (the degradation comes from the other edges' waves). The best phase of C drifts with the plate size
(291 / 240 / 186 deg at 3 / 4 / 5 lambda): path or phase not yet right. Other paths tried, worse: (i) along two
consecutive edges nose -> side corner -> tail 2.2 / 1.94, 5.6 / 1.23, 7.1 / 13.95; (ii) surface wave across the
plate nose -> tail 4.6 / 1.97, 7.5 / 5.39, 9.8 / 8.82. Per-edge form kept; next: the second shape to separate a
model fault from a feature of this diamond.

## PRIORITY ISSUE (user, 3 Dec 2026): the narrow peaks are missed by the angular grid -- to treat first

CODED 3 Dec 2026 (0.8.0, user: points 1-8, then levers (b) per-band lists + (d) main lobe only, flat_tol_deg and
edge_collinear_deg 1 deg): ser/peaks.py (flat regions within 1 deg, principal extents L1 / L2 by SVD, zone over
+-1 lobe at lobe / 4 along each axis narrower than 4 grid steps, threshold 10 dBsm with |Gamma|^2 of the material at
the band top; straight edges = collinear chains, circle every 1 deg in the wedge exterior, threshold 0 dBsm with
|w|^2, parallel circles shared), [peaks] in ser_params.toml (in the S1 stamps), s1_po.band_set (grid + cone shared,
peaks per band; forced mirror: the -X peaks replaced by images of the +X ones), S1 / S2 / S3 store S_peak_<band>,
Sb_peak / Se_peak, peak_az_deg_<band> / peak_el_deg_<band>; S3 refuses an S2 band with other peak directions;
s1_view adds them to the fine samples (maps / cuts unchanged). Count at 2 lobes (tools/count_peaks.py): F-117A +167 %
of the directions (Ku 497 zones, 87 601 directions; ram_generic only -7 to -12.6 dB), satellites <= +0.3 %. Computed
directions added at 1 lobe and per band: F-117A S +2 344, C +5 459, X +8 383, Ku +13 178 (on 52 611: +4 / +10 / +16 /
+25 %); FR 0, FR_B Ku +81, US Ku +12, US_B C / X +25, Ku +29, CYL_D25 Ku +28. Not run yet (no RCS computed). The S0
files of the second PC predate the pulled OBJs (and CYL_D50's has the old symmetry names): S0 to rerun there.
Engine check tools/check_peaks.py (3 Dec 2026, user's OK; engines only, no stage run), Ku 15 GHz: (1) PEC plate
0.5 m, normal at az 45.5 / el 30.5 (middle of a 1 deg cell): closed form 32.94 dBsm, best grid point within 3 deg
27.90 (-5.03 dB), zone 32.94 (+0.00 dB); (2) PEC plate 2 x 0.3 m, long edges oblique (az 20.3 / el 10.7), first-order
edges, level = largest singular value of S (polarisation-free): L^2 / pi 1.05 dBsm, circle max 1.05 (in the plate
plane), the best grid point near the circle 1.01 (one happens to lie close), median along the circle -2.19 dBsm vs
-20.42 over the grid points within 1 deg of it (+18.2 dB: the grid sits on the lobe flanks); the two parallel long
edges share one circle (360 directions; the other 162 of the 522 are the facet zones of the plate). Stage plumbing
(S1 -> S2 -> S3 files, 3D view) still to check on a real run (CYL_D25_L100 Ku proposed, from the GUI).

State on 3 Dec 2026, to be raised at the start of the next session (other machine):
- Found by the review Revue_SER_F-117A_S3.md (items 2.b, 2.c) and confirmed by a fine sweep of the F-117A (S 0.05 deg,
  Ku 0.01 deg, scratch script, 310 s): at the model's Angular step (GUI column, models.grid_deg; default
  angles.grid_deg = 1 deg, the F-117A at 1 deg) the narrow peaks fall between the grid points. Leading-edge normals
  (az 67.3 / 292.7, el 0): HH +10 dBsm in S, +8 in Ku, the whole-degree points 12-16 dB lower; bottom specular in Ku
  55.1 dBsm at el -91.2 against 37.9 on the 1 deg points (-17 dB). Medians and sector statistics hardly change; the
  peaks (what a radar sees as flashes at those aspects) are underestimated by 10-17 dB.
- Where the peaks are: a flat facet gives a peak at its normal, width ~ lambda / L; a straight edge gives a great
  CIRCLE of the sphere (all directions normal to it), width ~ lambda / L across, slow along. Parallel facets share a
  peak and parallel edges a circle. Multi-bounce peaks (e.g. the F-117A broadside corner Fuselage > Tail > Fuselage)
  do not follow simply from the geometry.
- Option A, fine zones (half-width 2 lobes, step lobe / 4; edges: band across their circle, 1 deg along), counted
  without symmetry nor overlap removal (upper bounds): FR S 0 / C 402 / X 2010 / Ku 3216 directions (16 facet peaks,
  no edge: none reaches 0.56 m), about +30 s over the 4 bands (5 ms / direction in Ku, 5 % more directions);
  FR_B similar; US ~5 edge circles -> +30 000 directions (~+50 %); US_B 18 000 (edges >= 0 dBsm) to 300 000 (>= -10
  dBsm); F-117A 100 000 facet + 135 000-440 000 edge directions in Ku: hours per band.
- Option B, exact computation at the top of each peak (one direction per facet peak, edge circles sampled 1 deg along,
  one row across), width from the closed form lambda / L stored with it: F-117A ~8 500 directions in Ku (~12 min at
  0.08 s / direction), little elsewhere.
- Proposal on the table: option A everywhere with the edge threshold raised to 0 dBsm (edge >= ~1.8 m), facet peaks
  >= 10 dBsm (PEC 4 pi A^2 / lambda^2 at the band top); zones derived from the model's own Angular step (only where a
  lobe is narrower than ~4 steps); the F-117A as the heavy case (B, or A with a higher threshold). Decisions open:
  A or B, thresholds, step along the edge circles (1 deg proposed), local maxima of the multi-bounce result now or later.
- Angular step 0.1 deg as a workaround (question of the user): physically enough for the satellites (Ku lobes 0.5-0.75
  deg, < 0.2 dB lost), not for the F-117A in Ku (lobes 0.05-0.1 deg, a few dB still lost). Cost ~60x the directions
  (FR ~6.5 M instead of 106 000): FR ~4-5 h over the 4 bands, F-117A unrealistic; memory: FR S2 file ~20 GB
  compressed for 2 bands (333 MB at 1 deg), probably above the 61.6 GB of RAM for 4 bands since a stage holds all its
  bands and bounce orders before writing (estimate, not measured). Proposed reference: FR at 0.1 deg in Ku only (time
  and memory measured, then the truth to judge the fine zones); a test, only with the user's OK.
- How the radar simulation will use the peaks (flashes as the aspect sweeps a peak) is decided at the truth-table
  integration.


Method: PO-SBR (ray tracing, Open3D/Embree; 3 bounces, 10 rays/lambda) + PTD/MEC edges (sharp >= 30 deg) later; PEC;
full HH/VV/HV/VH matrix; 11 points per band, bands read from app/radar_system.toml; grid 1 deg + 0.25 deg within 10 deg
of the nose; symmetries used. Reduction: frontal = power mean in a 5 deg cone; 30 deg table cells = power mean +-15 deg;
Gamma fit -> SW1/2 or SW3/4; depol in the frontal cone; frontal depth geometric; rcs_spread_db stays by hand.
Own parameter file SER_CALCULATOR/ser_params.toml (same schema as radar_system.toml). CLI + step counter.
Steps: S0 mesh check/repair, S1 PO + shadowing, S2 SBR, S3 edges, S4 reduction -> TOML, S5 full tables for the scenario sim.

Settled since: _B = satellite on an additional booster (user 1 Dec 2026); el +90 / roll = frame (+Y,+Z,+X);
radar polarisation = the app radar model's (aperture.tx_polarisation linear_ev, dual-pol RX) -> at S4 average the
co / cross RCS over the unknown roll of the TX linear pol. Still open: which table aspect_rcs_db takes (S, Ku, mean,
per band).

**Why:** the RV class values (0.135 m2, hand table, SW3/4, depol -20 dB, frontal_depth 0.3 D) had no computed basis.
**How to apply:** follow [[explain-before-coding]] and [[ask-for-every-variable]] at each S step; [[global-parameter-file]].

**State 30 Nov 2026 evening**: S0 DONE and validated by the user ("tout est validé"): 3 mesh params now V;
mesh.back_to_back = merge (US_B: 790 pairs merged, edges > 2 faces 1286 -> 181); angles.symmetry_rule = exact_only
(only US mirror x used; FR rot 180 and US_B mirror x not); reports in English; SER_CALCULATOR 0.2.0. Repaired models
written to models/<name>_S0_repaired.obj (models.repaired_suffix; originals untouched; read-back checked); S1 input =
out/S0/<name>_mesh.npz (carries two_sided flags + symmetries_used). Remaining edges > 2 faces (US 5, US_B 181) and 1
crack each are real junctions, left as is. Whole SER_CALCULATOR folder still UNTRACKED (git: out/ tracked or excluded
not answered). NEXT: S1 (PO + shadowing), explain before coding.

**S1 coded 30 Nov 2026 (0.3.0), user "tout validé"**: aspect convention (x_s,y_s,z_s) = (+Y,+Z,+X) OBJ, H = e_az,
V = e_el; ray-tube PO, analytic sinc footprint, per-band ray
grid, regular az/el grid; files ser/frame.py, ser/po.py, s1_po.py (--probe), s1_checks.py (plate/sphere/cylinder,
0.5 dB, run only with OK), s1_view.py (VTK RCS bubble, total, band centre, -30..40 dBsm, PNG + window). Probe run on
US_B: S 1.2 min, Ku 25.4 min full grid (8 workers, 69150 distinct directions). NOT yet run: checks, full S1, bubble.
Decisions 30 Nov 2026 evening: S rays_per_lambda 10 -> 20 (plate check +0.40 -> +0.11 dB), Ku kept at 10 (no
convergence run); PEC kept (results = upper bound); MATERIAL OPTION NOTED FOR LATER: per-OBJ-object reflection
coefficient table (MLI, CFRP, dielectric windows, absorbers), new step between S2 and S4, user to set the values.
GPU (NVIDIA Warp, RTX 4080) to consider before S2 after a profile of ray cast vs phase sums.
Symmetry test replaced 30 Nov 2026 (0.4.0, user): distance of the transformed surface to the original (Open3D),
accepted if 99.9 % of the area within 0.1 lambda_Ku_min (2.07 mm) and <= 0.5 % of the area beyond 1 mm
(angles.symmetry_rule = surface). Result: FR, FR_B both mirrors (+ diagonal, rot 90/180) -> 17244 of 70185 directions
(x4); US, US_B mirror x (x2). S2 TODO: transform the full-pol S matrix under the symmetries (S1 is scalar, HH = VV).
GPU engine 30 Nov 2026 (0.5.0, user chose full GPU): ser/po_gpu.py (NVIDIA Warp 1.19, one kernel = ray cast + phase
sums, float32 phase, float64 accumulation), physics.engine = gpu (cpu = ser/po.py reference), gpu_batch 256 (D).
Validated: checks unchanged (max 0.38 dB), GPU vs CPU on 200 directions x 4 models x 2 bands: median 0.0002 dB, max
relative |dS| 6e-4 of the peak (0.73 dB max only in deep nulls); ~2 ms per Ku direction on US_B (CPU 85 ms/process).
S1 results on disk: Ku from the CPU run (no x4 FR symmetry), S from the GPU-free CPU --bands S run at 20 rays/lambda.
Open: RCS bubble hides the model (semi-transparent bubble recommended vs smaller view.radius_at_top).
30 Nov 2026 late: radius_at_top 0.6 V, gpu_batch 256 V; S1 RERUN on the GPU (52.7 s, 4 models, both bands, FR x4
symmetry) = current results in out/S1; CPU results kept in out/S1_cpu_ref. Bubble views regenerated (semi-transparent
0.5, model visible). NEXT: S2 (SBR bounces 2-3 + cross-pol, symmetry transform of the full S matrix), explain first.
SER_CALCULATOR still untracked in git (out/ tracking not decided).
COMMITTED AND PUSHED 6ffabf1 (30 Nov 2026 late, user "cp"): whole tool (code, ser_params.toml, models incl.
repaired, out/**/*.md reports); out/**/*.npz|png|txt and out/S1_cpu_ref/ excluded in .git/info/exclude.
Views: parallel projection, rings labelled dBsm (m2), PNG = VTK 3D tiles x png_scale (3, status D) composed by
matplotlib (colour bar dBsm + m2, title); s1_cuts.py = exact polar cuts el0 / az0_180 / az90_270, HH + VV.
S2 DONE 30 Nov 2026 late (0.6.1): ser/sbr_gpu.py (SBR, PO at every hit, visibility ray for bounces >= 2, full pol,
symmetry bases M S M^T), s2_sbr.py, s2_checks.py (dihedral 0/45 deg, trihedral: max 0.43 dB; bounce 1 = S1 to 8e-6).
Rebounds 2-3 = 8-33 % of the power, median +1.5..3 dB vs S1. HV != VH off-specular (3-11 % of peak, PO-SBR limit)
-> user chose physics.reciprocity = average. S2 VALIDATED by the user as the basis of S4. Views / cuts: --stage S2.
All RCS scales labelled "dBsm (m2 equivalent)" (user). NEXT: S3 (edges PTD/MEC) then S4 reduction; explain first.
S2 committed and pushed a084eff (30 Nov 2026), rerun with reciprocity = average. US_B Ku +28.7 dBsm peaks explained to the user: flat side panels 0.78 x 0.23 m at x = +-197 mm, plate formula 28.8 dBsm.
30 Nov 2026 night (0.7.0, NOT committed since a084eff): S0 refines curved surfaces (ser/refine.py, limited to
edges > lambda_Ku/2, guard keeps flat panels; FR 89k -> 250k tri); stamps (ser/stamp.py: OBJ sha + result-param sha,
checks/view/speed params excluded) + run_all.py (recompute stale stages only, images; --plan, --force, --until).
S3 = first-order edges (Keller - PO, ser/edge_gpu.py) + edge-to-edge double diffraction along faces (hard pol,
ser/edge2_gpu.py, user option B). MoM reference (Bempp-cl, module bempp_cl, cached out/S3/mom_cache_*.npz; Mie
check +0.08 dB). Plate checks: median off-specular 0.7-1.3 dB, criteria revised by user (1 dB main lobe, median
1.5 / max 4 dB up to 70 deg, grazing documented); 2 points at the S main-lobe null still out. User rule: SER values
probable (mid-range), not optimistic [[ser-probable-values]].
1 Dec 2026 00:20: double diffraction fixed (pairs < edge_pair_min_lambda = 1 lambda left out [status D], pair dropped
in the sqrt(2/kR) transition zone of shadow / reflection boundaries, path checked on the face); stage-specific stamps
(ser/stamp.py STAGE_PARAMS). Full run_all done (~14 min), plan now "nothing to compute". S3 results sane: max = S2
max, S-band medians +0.4..+2 dB vs S2, Ku ~0, HV +2..6 dB in S. NOT committed (last a084eff). Next: S3 validation by
the user, c,p, then S4 framing.

COMMITTED AND PUSHED 3ae4bb1 (1 Dec 2026): S3 + refinement + stamps + run_all. NEXT: S4 framing (explain first).
DECISION 1 Dec 2026 (user): the RCS calculator's role is fulfilled with S3 (reasonably reliable truth tables). S4
"class values proposal" DROPPED: the radar's RV class is a designer's approximate model, not a copy of the truth.
The S3 tables are for the Truth (true targets of the simulation), integration LATER, probably as a simplified el/az
table of the useful RCS values for every el/az pair of interest (ship frame since 1 Dec 2026; radar pol = app's linear_ev, dual RX).
Today sim/geometry.py _aspect_tables uses the class table as truth. Optional later: comparison report class vs truth.
1 Dec 2026: GUI added (user "tout validé"): SER_CALCULATOR/ser_gui.py (PyQt5: models table with stage states from the
stamps, add / replace / remove models = only the models.names line rewritten, run_all in a QProcess with progress and
Stop = taskkill tree, image viewer maps / cuts / bubbles, reports, interactive 3D (s1_view --window-only), engine
checks); launcher "RCS Calculator.exe" at the repo root -> SER_CALCULATOR/RCS Calculator.bat (CRLF);
SER_CALCULATOR/requirements.txt. 1 Dec 2026 evening (user): every RCSC file moved out of app/ into SER_CALCULATOR
(launcher built by SER_CALCULATOR/tools/gen_launcher.py from its own launcher.cs, icon drawn by tools/gen_icon.py into
SER_CALCULATOR/assets/icons/, the frame of the app icons copied; these notes in SER_CALCULATOR/Documentation/Working_notes). Offscreen smoke test OK;
on-screen check by the user pending. COMMITTED AND PUSHED 54aa251 + c352832 (removal of stray Windows cache files SER_CALCULATOR/%SystemDrive%/... committed by mistake, still in the history of 54aa251; excluded in .git/info/exclude). Before any git add, check git status for stray folders.
1 Dec 2026 (COMMITTED AND PUSHED d7d3ac3): bubble style of the user's reference picture (RdYlGn_r, opacity 0.45,
sage-green satellite with dark-green sharp-edge lines on a top layer, soft shading; validated); maps 300 dpi
4800 x 2520 nearest (map_dpi status D), new s1_maps.py (redraw maps from results, called by run_all --images);
reference circles in two fixed planes el 0 (blue) and az 0/180 (red), billboard labels placed per view at the
screen top-right point of their circle, hidden when their plane is seen edge-on (ring colours status D).

1 Dec 2026 afternoon (COMMITTED AND PUSHED ca2cf1d): whole tool aligned on the SHIP frame of the radar app (user, all recommendations): OBJ axes = ship frame (+Z nose), aspect frame (x_s,y_s,z_s) = (+Z,+X,+Y): nose az 0 / el 0, az +90 = +X (face 0), el +90 = +Y (face 90); symmetries defined about the nose (ser/mesh.py symmetry_obj, aspect-frame names); satellite + CYL_D50_L100 OBJs turned (x,y,z)->(z,x,y) in place; check shapes via ser.frame.from_legacy; prepare_model.py (rotation onto frame.* + flat caps on openings). models.names left out of the stamps. LP_NISO (the app's low-poly ship) is OUT OF SCOPE of the RCS calculator (user 1 Dec 2026): not to be computed. Recompute of all models + engine checks pending (needs the user's OK / permission).

1 Dec 2026 evening (user, step by step; COMMITTED AND PUSHED with this note): RCSC files segregated into
SER_CALCULATOR (launcher, icon, notes; see above); new icon (grey satellite in a turbo RCS bubble, frame of the app
icons). Display: one font for every product (view.font = DejaVu Sans, ser/fonts.py); grey solid model in front of the
bubble (model_style solid, model_on_top true, rgb 0.60, edges 0.25); GUI 3D preview of the selected model
(ser_preview.py: corrected mesh else source OBJ, framed like the table, square at opening, zoom on the outline, no
triad); 3D window: MSAA x8 (view.window_msaa, status D; translucent bubble then by OIT), clipping range from the bubble
layer (holes through the bubble seen along an axis), colour bar flush right with its own title, top-centre block
(model, stage, band; frequencies computed in MHz; what is shown), bottom-left keys F (band mean <-> band centre),
P (projection), X (export), mouse rotation (ser/arcball.py: by displacement since 2 Dec 2026, view.rotate_deg_per_side, the arcball stalled outside its circle; roll Ctrl + left; pivot = model centre even
after a pan). Bubble: view.frequency = band_mean (mean in m2 over the band; maps and polar cuts stay at the band
centre); reference dots = mean RCS in a 3 deg cone (view.ref_cone_deg) over the band, solid-angle weighted
(a single sample had put FR_B 3 dB under FR at az 90: interference dip). Validation: CYL_D25_L100 (the cylinder of
the MathWorks rcscylinder example, r 0.125 m, h 1 m) computed; validation_cylinder.py draws the MathWorks layout
(el_MW = 90 - angle from the nose) with a PO closed form (side sinc^2 + end discs): S band and the D50 cylinder within
0.1-0.6 dB of the closed form at broadside and ends, lobes matched; in Ku the 1 deg grid does not resolve the ~1.2 deg
side lobes. Still open: VTK's Ctrl+left spin and perspective dolly still use the focal point (offered to bind them to
the pivot); the 3D-window triad labels can overlap when two axes are aligned on screen.

1 Dec 2026 late evening (user; COMMITTED AND PUSHED with this note): 3D window: scale reduced (half height, centred,
labels 12, title 14), ticks every 10 dB everywhere (view.tick_step_db 10), triad bottom right, picture centred
(WINDOW_SHIFT 0), opens in perspective (view.window_projection), reference dots presets track (3 deg cone) /
detection (exact aspect) by view.ref_preset and key C, both following band mean / band centre (key F); bottom centre
"RCS from current aspect (Az, el)": the RCS the ship would see from the viewer's place, per preset and field.
Realistic aspect spread (discussed): one detection = fixed aspect (band mean is the right summary), a track of
seconds = a few degrees (LOS rate ~ v_t / R), decorrelation ~ lambda / 2L in angle, c / 2L in frequency; the cone is a
display summary only, the radar sim will read the el/az truth table at the true aspect. New model F-117A (user's OBJ,
ship frame already: nose +Z, up +Y, metres): its 21 landing-gear groups removed (wheels, struts, jaws; gear and bay
doors already closed in the file), everything else untouched; added to models.names; computation S0-S3 launched
(Ku is long: ~35 min for S1 alone), its results not yet in this commit.

1 Dec 2026 night (user; COMMITTED AND PUSHED with this note): wording "<band> band" and "center" in every displayed
text (view.frequency value band_center; data key centre_obj_m unchanged). FINE SIDE BAND (option B, user): the 1 deg
az/el grid has its poles at +-Y on the side ring, so the narrow broadside lobe and roll-narrow features were sampled
finely near +-Y only (a symmetric model looked asymmetric, FR_B 6 dB between +-X and +-Y); angles.side_fine_deg 0.25,
angles.side_fine_half_deg 3 add 36 000 directions (off-nose 90 +- 3 deg, all rolls) to the fine list stored as 'cone'
by S1-S3 (ser/frame.side_band; n_nose_cone separates them). Display (s1_view): in the fine zones each grid point = mean
in m2 of the fine samples under a Gaussian of the area of a 1 deg cell (disc_mean; cell means and a sharp disc were
pole-dependent, checked on CYL_D25_L100: outline now 15.6 dBsm at every roll); track cone = mean of the fine samples
when it fits in a fine zone; detection = nearest computed sample. Consequences: the bubble shows ~1 deg means in the
fine zones (lobes narrower than 1 deg read lower than their peak); the tail (-Z) has no fine cone. All results
stale: recompute on the user's call (FR, FR_B, US, US_B recomputed from the GUI at 22:27). GPU crash 1 Dec 22:22
(Warp CUDA error 999 then "GPU is lost", machine frozen, power button) during S2 of the F-117A: no TDR / bugcheck; 15
unclean shutdowns since Jan 2026 without bugcheck; a custom V/F curve in the MSI Afterburner Startup profile (+60..+165
MHz at 525-900 mV); advised: reset Afterburner, check the 12VHPWR connector and PSU, power limit for long runs
(nvidia-smi -pl 250). run_all now finishes each model (stages then images) before the next; the GUI table follows the
result files live during a run (file dates polled every second, files being written read as not computed).

1 Dec 2026 late night (user; COMMITTED AND PUSHED with this note): bands S / Ku / both selectable in the GUI
(Computation, "Bands") and by --bands in run_all and S1-S3; every stage file keeps the bands computed so far, each
with its own stamp (stamp_<band>; ser.stamp.save_bands / band_state; older files read with the file stamp); the table
shows per stage the bands up to date ("✔ S+Ku", "✔ S", "✔ S  ⟳ Ku"); images and 3D view only for computed bands.
Half (mirror X): GUI column writing models.force_mirror_x; the left/right mirror is imposed (approximate for a model
not exactly symmetric), only that model's stamps depend on it, the +X side of every mirror pair is the one computed
(F-117A: 52 611 directions instead of 104 766); the preview shows the mirror plane (orange) and the half not used
(-X, red). 3D window: every screen text and the colour bar on a third layer over the model. Progress totals of S2/S3
follow the real chunk count (the engines cut finer chunks for memory). F-117A half model, S band: S0 1.6 s, S1 319 s,
S2 running at commit time.

2 Dec 2026 (user; COMMITTED AND PUSHED with this note): MATERIALS M1 + M2. Library [materials.*] in ser_params.toml
(aluminium pec, cfrp conductor 1e4 S/m, gfrp dielectric 4.5-j0.07, ram_generic coated_pec 1.5 mm eps 10-j1 Debye mu
chi0 15 fr 1 GHz, plexiglas slab 12 mm 2.6-j0.013, gold_canopy sheet 10 ohm/sq, ir_mirror sheet 0.25 ohm/sq; status D,
probable mid-range), material_assign.default_material aluminium, editor_angle_deg 30. Assignment per source OBJ
polygon in models/<model>.materials.json (obj sha checked); editor ser_materials_editor.py (GUI Materials...): macro
faces by the angle criterion (cylinder = 3 faces), click / Shift-click, OBJ groups, legend of areas; preview coloured by
material. S0 keeps tri_face (source polygon per triangle). M2 physics: ser.materials.reflection (tangential-E gammas,
transmission-line model, e^{+j omega t}), tables by 0.5 deg; ser/sbr_gpu _sbr_mat_kernel (path traced once, fields per
frequency, reflection by gamma_TE / gamma_TM, PO currents J and M of the total field; = PEC to 1e-13 in theory, 1e-7 on
the GPU); S1 uses it with one bounce when a model has materials; symmetries the assignment breaks are dropped; stamps
include the model's assignment and material values. materials_checks.py (GUI button): plates vs |gamma|^2 0.0000 dB,
material kernel vs PEC kernel <= 1.6e-7 on every model. The user set FR's IR telescope mirror (896 polygons, 0.046 m2,
concave, facing the nose 7-10 cm behind the aperture): FR recomputed, nose -0.01 dB, the rest unchanged. Limits until
M3 / M4: slab and resistive_sheet reflection only (no transmission), edges (S3) perfect conductor.

2 Dec 2026 (user; COMMITTED AND PUSHED with this note): MATERIALS M3. ser.materials.transmission (t_TE / t_TM of a
free-standing slab or resistive sheet, ABCD between two Z0), tables (n_mat, nf, n_angle, 4 [r_TE, r_TM, t_TE, t_TM], 2);
BRANCH_MIN 0.03 (a branch under it over the band is not made), MAX_CROSSINGS 2 on the way back, a transmission counts as
a bounce (physics.max_bounces 3), lateral shift of the slab neglected (user's OK to all). ser/sbr_gpu _sbr_tree_kernel:
ray tree (<= 2^(nb+1)-2 nodes) traced once, fields per frequency from parent to child, return path through transparent
surfaces multiplied by their transmission; a transparent facet with the radar on its unlit side is excluded (found by
the check: it radiated forward through itself); opaque facets keep the PEC behaviour (= PEC kernel to 1.6e-7). Used by
S1 / S2 whenever a model has a transparent material. Checks (materials_checks.py parts 3-4): metal plate 7 / 11 cm
behind plexiglas vs one round trip -(r - t^2 e^{-2jkg}) <= 0.010 dB / 0.26 deg, gold canopy and IR mirror <= 1e-4 dB,
|r|^2 + |t|^2 <= 1. FR unchanged (mirror transmission -58 dB, under the threshold). Next: M4 (edges of non-metal
surfaces in S3, reports per material).

2 Dec 2026 (user; COMMITTED AND PUSHED with this note): MATERIALS M4. S3 edge pieces in classes of the materials of
their two faces (ser.materials.edge_classes / edge_groups, classes of equal weight within EDGE_MERGE 2e-3 merged), each
class computed by the PEC edge engines and weighted by w = (rho_a + rho_b) / 2, rho = -(gamma_TE + gamma_TM) / 2 at
normal incidence (1 = PEC; open sheet edge: rho of its face); double diffraction: pairs in a class w^2, across classes
w_c w_d via S(c u d) - S(c) - S(d); first-order approximation (no Maliuzhinets impedance wedge), stated in the S3
report with a table of edge length and weight per class. All-PEC models keep the former path; decomposition with unit
weights = one run to 1e-16 (FR). The user then added ram_generic to FR (0.86 m2): the assignment is not symmetric
(3.7 % of the area under the mirrors, 1.8 % under the 90 deg rotation), so FR loses its 5 symmetries (~104 000
directions instead of 21 717, ~15-25 min); FR NOT recomputed at commit time; options offered: fix the assignment /
a Symmetrise button in the editor, or compute as is.

2 Dec 2026 (user; COMMITTED AND PUSHED with this note): materials editor: Ctrl + click adds / removes a face; Ctrl +
drag rectangle (hardware selection of the visible cells): left to right = polygons entirely inside (window), right to
left = every visible polygon touched (crossing), Ctrl + Shift removes; the rectangle selects polygons, not whole macro
faces (a rectangle over FR's ribbed band had selected the whole body, one macro face at 30 deg). Later on 2 Dec 2026 (user): the rectangle selects whole faces again, but only those lying for more than material_assign.box_face_share = 0.5 of their 3D area in it (triangle centres on screen), both directions alike; a face only touched (FR's body behind the band) stays out. Symmetry test of the
materials fixed: the image of each triangle centre matched to the closest triangle of the surface (Open3D
compute_closest_points) instead of the nearest centre (FR read 0.4-0.8 % asymmetric, exact 0.013-0.028 %: its 5
symmetries kept, 21 717 directions); threshold 0.1 % of the area (in the code). Closing the editor crashed the GUI
(Qt5Core 0xc0000409 = uncaught Python exception in a Qt slot, no console): every close path goes through done()
(save prompt, 3D view released once), the dialog deleted after use; ser_gui installs an error hook (out/gui_errors.log
+ message box, the window survives); not reproduced by script, the log will name the cause if it comes back. FR's
current assignment (user): ram_generic 1.063 m2, aluminium 0.623, cfrp 0.358, ir_mirror 0.046, gfrp 0.0006; FR NOT
recomputed (user: compute nothing). README rewritten (window, 3D view keys, directions, materials, planned work).

2 Dec 2026, afternoon (user; COMMITTED AND PUSHED with this note): materials editor: material list as tall as its
rows (scroll bar only when the window is too short), the selection's material(s) shown beside its area, minimise /
maximise buttons instead of "?", title = the assignment file + "*" while unsaved; clicks no longer pick the edge lines
(thin faces were unselectable, the line id was read as a triangle id; same filter in the rectangle); near clipping plane
fitted to the vertices in view (ser/near_plane.py; zoomed in close, hidden geometry pierced the model); Check symmetry
button (MT.symmetry_check, shared with s1_po.prepare through MT.mirror_partners / MT.SYM_BREAK_MAX): table report,
geometry misses (> mesh.symmetry_area_tol_m) apart from material breaks, the polygons of the breaks selected, red boxes
and arrows on a top layer (material_assign.break_box_* / break_arrow_*, proposed values, status D); open3d imported
before PyQt5 in ser_gui / the editor (after Qt its DLL fails to initialise). Mouse rotation of every 3D view by
displacement (view.rotate_deg_per_side = 180, user): the arcball stalled outside its circle. GUI tooltip: out of date
also when the model's materials changed (already in the S1-S3 stamps). FR assignment (user): the 4 fittings at +-45 /
+-135 deg (z 0.524 m) all cfrp except their gold_canopy lens, their 4 bases gfrp -> cfrp; the diagonal mirror and the
90 deg rotation went 6.98 -> 0.57 cm2 of material breaks (0.0027 %, the lens / body contact), the 5 symmetries kept.
FR S1-S3 out of date, NOT recomputed.

**2 Dec 2026, evening: F-117 models.** Two Sketchfab F-117 studied with Blender 5.3 (headless export, modifiers
applied): Rhine_Lab_Muelsyse (CC BY, 196 triangles, one closed shell, exact left/right symmetry, no interior, but
small fins and no canopy / intakes / nozzles) and andertan (CC BY-SA, 8 396 triangles, belly missing (18.9 m2 open),
66 pieces, scale x1.21 and unequal per axis): Rhine added as `F117_RHINE`, then removed by the user (results inconsistent),
andertan not kept. The user judged the F-117A fins more realistic, option A chosen (clean the F-117A, autonomous):
- interior groups never hit by rays from outside: CockpitTub, Panels, Seat (cockpit), GBU-27L / R, Hook, FLIRBox
  (0.7 %); the canopy glass and the FLIR window are gold_canopy (resistive sheet, ~10 % of the power transmitted),
  so the cockpit and the FLIR box are KEPT; only GBU-27L, GBU-27R and Hook (behind opaque ram_generic doors) removed:
  8 152 -> 5 262 triangles, exterior first hits unchanged;
- no opening to close: the remaining loops are covered by separate panes (glass, FLIR window; PO two-sided);
- planarity: in the original 90 m2 (26 % of the area) of triangles tilted > 1 deg from their polygon's plane (71 m2
  on the fuselage, up to 40 mm of twist over 3.4 m), i.e. split specular flashes in Ku. Every polygon made planar
  (iterative projection on the best-fit planes, coincident vertices moved together, mirror pairs averaged; vertex
  moves median 0.01 mm, 99 % 27 mm, max 66 mm at the fin roots), uniform rescale x1.00099 back to the original length:
  0.59 m2 left out of plane, all in 86 sliver quads 1-2 cm wide that became bow-ties (planar, overlapping halves);
  narrower constraints or an anchor to the original positions tried: worse (flips in the free slivers, or folds kept);
- topology unchanged (8 083 edges, 412 boundary, 60 components); the S0 mirror test still fails (asymmetric
  antennas / DLIR / FLIR: 0.40 % of the area beyond 1 mm), forced mirror kept; materials carried over (2 823
  ram_generic, 16 gold_canopy); original kept as models/F-117A_original.obj (not in models.names).
F-117A S0-S3 out of date, NOT recomputed (the user computes from the GUI).

**2 Dec 2026, evening: outputs by model (user).** `out/<model>/<stage>/` for the files of one model and one stage
(names unchanged), `out/_common/<stage>/` for the files common to the models (S0 summary, engine checks, progress
files, MoM caches), `out/_common/` for the run_all log, stage_times.json, validation/, the GUI error log; one module
`ser/outpaths.py`, the 17 scripts / modules that built paths now go through it (or its layout). Existing outputs moved
(no recomputation; the stamps do not depend on the paths); F117_RHINE leftovers deleted (user).

**2 Dec 2026, late: line endings, S1 skipped, progress bar (user).** OBJ hash read with CRLF as LF (ser/stamp.py
file_sha: git checks the OBJ out CRLF on one PC, LF on the other). run_all skips S1 (S2 does the first bounce again
and keeps it apart, Sb_<band>[:, :, 0]; S3 uses S2 only; --with-s1 for diagnosis). Progress bar weighted by the
expected durations (stage_times.json, with the per-band time and fixed cost of the GPU stages), followed live inside
the running step, images of a model in one step (render_all.py). Speed work: never tuned on one model
([[no-overfit-one-model]]).

**DEFERRED (user, 2 Dec 2026): frequencies 2-18 GHz entered by the user.** L band dropped (1-2 GHz: parts of
0.25-1 m are in the resonance region, PO / SBR / PTD not valid). 2-18 GHz is in the validity domain already used
(2 GHz = 23 % under the S band; cylinder D25 ka 6.8 -> 5.2). Work: (1) a list of frequencies from the user, S / Ku of
the radar kept as a preset; (2) automatic grouping into sub-bands, one ray grid and one edge segmentation per group at
its top frequency; (3) a ray density rule as a function of f (today 20 / lambda in S, 10 in Ku, no Ku convergence run);
(4) outputs / stamps / GUI / maps / cuts by frequency group instead of band name (~90 places, ~20 files: the largest
part). Revalidate the canonical checks and the MoM at 2 and 18 GHz; review the material values (chosen for S / Ku).
Cost ~ f^2 per group (18 GHz ~ 1.65 x the Ku now, 2 GHz ~ 0.6 x the S now). Decisions to take then: input form
(isolated frequencies or ranges + points), group relative width, ray density rule, whether the radar tables stay S / Ku.

**2 Dec 2026, night: S2 GPU kernel speed (user, criterion max |dS| / max |S| <= 1e-4).** Bench tools/bench_sbr.py
(256 directions, FR / US_B / CYL_D25 / F-117A, S and Ku; reference out/_common/bench/bench_ref.*). Profile: per-frequency
work 25-73 % of the time, bounces >= 2 62-83 % for ~5 % of the hits, 34-69 % of the rays miss. Done in ser/sbr_gpu.py:
work arrays with the row of rays last (coalesced; most of the gain), branch test stopped at the first coefficient,
row sums on the GPU, phase / sinc rotation over evenly spaced frequencies in the PEC kernel (exact float64 step; a
float32 step gave 1.8e-4), acos hoisted (no gain, the compiler did it). Per direction: F-117A S 34.0 -> 17.8 ms, Ku
186.5 -> 72.3; US_B S 1.50 -> 0.66; CYL S x3, Ku x2.1; FR x1.25-1.3. Tree kernel identical to the reference (gap 0),
PEC kernel <= 1.9e-5. Engine checks S2 / materials / S3 pass; S2 closed forms identical with the old kernel; first
bounce vs S1 5.2e-5 -> 5.6e-5 (F-117A Ku). Still open: phase rotation in the tree kernel, tighter ray grid (piste c).

**2 Dec 2026, night: F-117A planarisation UNDONE (user: "le F-117 corrige a recupere beaucoup d'imperfections").**
Measured against F-117A_original.obj (same vertices and faces, positions only): 2 157 of 3 018 used vertices moved
> 5 mm (max 73 mm, rudders; fuselage 55, panels 52, tail 30), 425 edges smooth in the original (< 1 deg) became
creases > 2 deg (314 > 5 deg), 94 triangles flipped (0.9 m2, the bow-tie slivers), 767 triangles turned > 10 deg.
Forcing every polygon planar with shared vertices folds the neighbours: worse than the twist it removed.
models/F-117A.obj now = the original vertex positions exactly (no rescale) with GBU-27L / R and Hook still removed;
materials unchanged (same faces), obj_sha updated; S0 rerun (5 262 triangles, 347.58 m2). Accepted: the original's
slight twist (up to ~1 deg between the two triangles of a quad), which can split a specular flash in Ku. S2 / S3 of
the F-117A out of date.

2 Dec 2026 (late): polar cuts -- silhouette of the object at the centre (S0 mesh projected on the cut plane, in the
plot's orientation, cuts.silhouette_frac 0.30 / grey 0.5 / alpha 0.4, drawn over the curves as one off-screen mask:
under them it was hidden by the dense curves near the floor); radius scale per image min - 5 / max + 5 dBsm
(cuts.scale_margin_db; min over HH / VV only, HV cut at the bottom, not drawn when wholly below). Maps and bubbles keep
the fixed -30 / +35. Legacy per-stage folders out/S0..S3, S1_cpu_ref, validation and the old root .txt (untracked,
left behind by the move to out/<model>/ in 567a004) DELETED by the user's choice, CPU S1 reference included.

2 Dec 2026 (late): GUI table -- groups Info / Computation parameters / Results (Last computed in Results), one frame,
header line; Half -> "Render half (mirror X)"; Refine curves -> "Faceted object (no auto-smoothing)" (ticked = in
models.refine_off, box reversed); window 2560 x 1440 cut to the free area (maximised on a smaller screen); preview at
launch as wide as the table leaves. run_all lock out/_common/run_all.lock (a second run had put the bar at 100 %).
Per-model ANGULAR STEP (user): column "Angular step (°)", models.grid_deg {model: step} (excluded from the global
stamp, __grid_deg__ in that model's S1+ stamps), 0.1-10 deg snapped to 30/n with <= 3 decimals (ser.stamp.snap_grid),
confirmation with time (run_all.estimate scaled by ser.frame.n_directions; stage_times records grid_deg), RAM, disk;
fine cones dropped when step <= nose_fine_deg; bubble coarsened to >= 1 deg (s1_view.coarsen, m2 cell means).
Estimates at 0.1 deg: F-117A ~100 h S+Ku, 17 GB RAM per band, ~15 GB disk. Not yet run end to end at another step.

2 Dec 2026 (late): MATERIALS LIBRARY merged with the user's Materiaux_SER.xlsx (accepted): 31 materials in 8
categories (materials.<m>.category; MT.CATEGORIES order); every metal = generic_metal (pec, |Gamma| >= 0.998); cfrp
sigma 1e4 -> 3e4 (FR results now out of date); new: kevlar_epoxy, carbon_carbon, c_sic, radome_quartz, scfs,
pyroceram, si3n4, alumina, polycarbonate, glass_windshield, alon, sapphire, spinel, zns, znse, ram_thin_ku,
ram_thick_s, pu_erosion, silica_phenolic, carbon_phenolic, cork_p50, osr, solar_cell, betacloth (standard thicknesses
validated by the user). Editor: folding tree by category (open = used by the model), per line model, R / T at normal
incidence at each band centre, parameter text. THICKNESS OVERRIDE per face / selection (user): materials.json
"thickness_mm" {mm: ranges}, key '<mat>@<t>mm' resolved by MT.Library (variant of a slab / coated_pec); assigning a
material resets the faces to its standard thickness; in the stamps only when overrides exist. Stamps of existing
models unchanged (category / label kept out of stamp_text).

2 Dec 2026 (night): S3 DOUBLE DIFFRACTION IN THE PROGRESS (user): its notes went only to out/_common/S3/progress.txt,
the GUI bar / run_all saw nothing for minutes (Ku: most of the stage). Now each chunk is a counted step
('<model> double diffraction r/R <band>: chunk j/n'), the runs (one per edge group + one per pair of groups) and their
chunks counted before the first band (edge2_gpu.pair_count / Edge2Engine.n_chunks, checked equal to the real cut on
F-117A: S 3 runs x 206, Ku 206 + 286 + 294). F-117A Ku: 64313 pair pieces (0.5 lambda at 14.5 GHz), 15.3 M pairs
(22x S), about 1.3 s per chunk of the large runs: ~12 min, not hours. Table of the materials editor: R and T in
separate columns, centred under their headers.

2 Dec 2026 (night): BUBBLE PNGs RENDERED OFF SCREEN (user: no window while the images are drawn): s1_view
--no-window / view.outputs without "window" -> win.SetOffScreenRendering(1) (plain vtkRenderWindow, not Qt: works).
Checked on CYL_D25_L100 S3 band S: the 4 views off screen vs on screen identical to the pixel (max diff 0). Maps and
polar cuts were already drawn without window (Agg). Materials editor: Descr. column (materials.<m>.label, not in the
stamps), Clear the selection button removed (a plain click beside the model clears it).

2 Dec 2026 (night): ANGULAR STEP TEST on CYL_D25_L100 band S (approved): 2 deg -> grid 91 x 180 + cones 41025
(57405 directions as n_directions), 0.25 deg -> 721 x 1440, no cones (1038240), stamps ok, Ku dropped from the file
as designed (other grid), median HH S3 -18.8 / -18.9 dBsm (1 deg state about the same), 0.25 deg run 295 s; 1 deg
state restored from a backup (S and Ku ok). Images present, not looked at one by one.

DECIDED (user, 2 Dec 2026): FREQUENCY SWITCH 2-18 GHz, CALCULATOR ONLY (the radar keeps S / Ku, reads its frequency
from the tables later by interpolation). Four sub-bands S 2-4, C 4-8, X 8-12, Ku 12-18 GHz, each its own ray grid;
11 frequencies per sub-band at the centres of 11 equal slices (no duplicate at 4 / 8 / 12); rays_per_lambda S 20,
C / X / Ku 10; tables = mean RCS and spread per slice (the coherent RCS varies every ~7 MHz on 20 m: not followed);
images of every sub-band at its centre frequency; all S / Ku results recomputed (git tag of the S / Ku state first).
Cost estimate F-117A 1 deg: ~3-4 h (S2 + S3) against 1.5 h for S + Ku. NOT CODED YET: plan to be approved.

2 Dec 2026 (night): 2-18 GHz CODED (plan approved; git tag avant-2-18GHz = the S / Ku state). frequencies.bands
{S [2,4], C [4,8], X [8,12], Ku [12,18]} replaces the radar file's bands in P.bands() (P.radar_bands() keeps them for
the later integration); frequencies.placement slice_centres (po.band_freqs); rays_per_lambda S 20, C / X / Ku 10.
Estimates: run_all.one_weight = (rpl * f_top)^2 * n_freq, records now carry band_w; older records read with
LEGACY_BANDS (S 2.6-2.93 / 20, Ku 13.5-14.5 / 10). Reports S2 / S3 keep the rows of the bands kept from the earlier
run (ser/report.merge_kept); S3 report: new table RCS against frequency (mean of the power and median per frequency).
S0 depends on the shortest wavelength (symmetry tolerance, refinement chord): meshes may be refined finer at 18 GHz.
Every result out of date; full recomputation estimated 4.8 h (F-117A 3.9 h). Not run yet (ask first).

2 Dec 2026 (night): OPTIMISATION CANDIDATES (code read only, nothing measured or changed; user: not tuned on one model)
1. Double diffraction kernel (edge2_gpu._pair_kernel, ~95 % of S3 in Ku, pairs ~ f^2): per pair and frequency 5
   transcendentals (2 sinc, cos, sin, sqrt) -> phase / sinc recurrence over the evenly spaced frequencies (as the SBR
   kernel, uni); direction-independent pair geometry (r, Rab, oa / ob tests, hoa.hib) recomputed per direction ->
   computed once, pairs with ok = 0 or failing the grazing test dropped before the direction loop.
2. SBR: 34-69 % of the launched rays miss (rectangle over the projected box) -> tighter footprint per direction;
   per-hit accumulation in float64 global memory (8 RMW per frequency) -> float32 partial sums (row sum in float64).
3. Fine cones (39 % of the directions at 1 deg: 41025 of 106185) sized for the F-117A (24 m): for the satellites
   (1.3-1.9 m) the lobe lambda / L is 2.9-4.5 deg in S -> fine zones by band and model size (needs a grid per band).
4. Ray density S 20 / lambda now at 4 GHz (3.75 mm, finer than the validated 5.1 mm of the old S): 15 / lambda gives
   5.0 mm -> S rays / 1.8.
5. Overheads: savez_compressed of ~600 MB raw per stage (zlib, one thread, 52 %); images and CPU phases could overlap
   the GPU computation of the next model in run_all.

Optimisation 1 applied 3 Dec 2026 (ser/edge2_gpu.py, Edge2Engine(fast=True), the former kernel with fast=False):
direction-free pair geometry once, valid pairs compacted host-side, transition test as k < kth, sin / cos recurrence
over uniform frequencies. Checked against the former kernel (CYL_D25_L100, FR, US_B, F-117A; S and Ku; 3000
directions): the same pairs used per direction, max |dS| / max |S| <= 5.4e-3, dB gap median ~1e-5 (worst 0.32 dB,
cylinder Ku, cells within 30 dB of the max); speed only x0.9-x1.6 (F-117A Ku x1.1): the kernel is not the bottleneck.
F-117A S after the 2-18 GHz switch (26 min) against the backup: medians within 0.1 dB, maxima within 0.02 dB, cell
gaps 1.3-3 dB from the frequency offsets of the two grids (3 and 13 MHz; lobing period c / 2D ~ 7.5 MHz).

Review Revue_SER_F-117A_S3.md (3 Dec 2026), answers:
- 2.a third cut: data right (0 deg = +X, 90 deg = +Y); the titles now state 0 and 90 deg of each plane (s1_cuts).
- 2.d broadside peak (az 90 / 270, el 0; HH +7.4 dBsm S, +13.4 Ku): a real corner of the shape, third bounce
  Fuselage > Tail > Fuselage (aft top of the fuselage 19 deg, canted tails 45-50 deg), near grazing where ram_generic
  attenuates only 2-4 dB TE per bounce; the internal boxes (bomb bay, gear) are hidden (0.12 m2 of 30 m2 seen).
- 3 (PEC assumed): wrong, ram_generic on 99.4 % of the area. 2.e common radial scale: refused, one scale per image (user).
- 2.b / 2.c: fine sweep (S 0.05 deg, Ku 0.01 deg; user) on the edge normals and the top / bottom speculars.
- 4.4: s3_checks.py item 2, diamond PEC plate (sweep 67.5 deg, sides s3_mom_plates, now C 0.2 / X 0.15 m too: the
  checks stopped at C since the 2-18 GHz switch), HH gap <= 2 dB in the edge-normal lobes (user), elsewhere documented.
- Fine sweep result (F-117A, 310 s, scratch script): the 1 deg grid misses the narrow peaks. Leading-edge normals
  (az 67.3 / 292.7): HH +10 dBsm S, +8 Ku, the whole-degree points 12-16 dB lower; trailing edges small (peaks at
  109.5 / 115 deg, not at 112.5: other sweep). Bottom specular Ku 55.1 dBsm at el -91.2 vs 37.9 on the 1 deg points
  (-17 dB); S +4 dB; top +0 / +1.6 dB. Remedy to decide: fine zones around the facet and edge normals (optimisation 3).
- s3_checks result (3 Dec 2026, out/_common/S3/checks.md; MoM 77 min, cached in mom_cache_diamond_<band>.npz):
  first pass judged the lobes at 22.5 / 157.5 deg instead of the edge normals 67.5 / 112.5 (edges at 90 - sweep from
  the nose axis): fixed, rerun 38 s. Mie +0.079 dB. Square plates pass in S, C, X, Ku (HH median off-specular
  1.42 / 0.88 / 0.69 / 0.69 dB, VV 0.64 / 0.53 / 0.80 / 0.80). Diamond, HH, against MoM: within +-2.5 deg of a
  normal max |gap| 1.65 (S) / 1.78 (C) / 1.67 (X) / 1.67 (Ku) dB; points within 10 dB of the lobe peak 3.5 / 2.3 /
  2.2 / 2.2 dB; whole zone +-asin(lambda / 2a) (+-9.6 deg in S) 21.2 (S, null at 58 deg) / 6.9 (C, flank 74 deg) /
  7.6 (X, Ku, flank 62 deg): the 2 dB criterion fails on the flanks and nulls only. Peak level right: S 67 deg PO +
  edges -15.2 dBsm, MoM -13.6, closed form L^2 / pi -15.4 (edge model ~1.5 dB low at the top, item 2.c not an edge
  model fault). X = Ku exactly (same size in lambda, 5 lambda). Gaps on the flanks: nulls placed slightly off, corner
  diffraction not modelled. Criterion to decide (user): 2 dB in the lobe core (+-2.5 deg or half-power width; all
  bands pass, recommended), or 4 dB on the points within 10 dB of the peak over the whole zone, or kept as is (fails).
- Corner diffraction DROPPED (user, 3 Dec 2026, after a check): source NASA N90-11206 (Polka, Balanis), part A,
  section B, eq. 33-46 (Pathak-Burnside coefficient used by Sikta 1983). In far-field backscatter it reduces to
  j / (8 pi k cos beta0) {|F(.)| -/+ |F(.)| / cos psi}, i.e. exactly the end-point term of the truncated equivalent edge
  current that the sinc integration of ser/edge_gpu.py already holds, times |F| <= 1 (0.545 = -5.3 dB at 22.5 deg).
  Scratch check (numpy, 4 Keller half-planes, diamond in-plane HH; reproduces the S3 engine to 0.01 dB), median gap
  to the MoM within +-20 deg of the tips: engine 20.2 / 19.6 / 15.8 / 15.8 dB (S / C / X / Ku); corners added (double
  count) 16.0 / 15.6 / 12.0 / 12.0 and the edge-normal lobes +6 dB (criterion 2 dB broken); corners replacing the end
  points (the correct form) 24.4 / 24.5 / 21.0 / 21.0. The missing level near the tips is guided waves (edge waves,
  surface traveling waves): next step, surface waves (user, 3 Dec 2026).
- Found in the same check: in the plate plane VV (E normal to the zero-thickness diamond) the MoM is exactly zero
  but PO + edges gives -16 to -47 dBsm (the hard Keller term of the edges seen across the plate, phi = 0, exact grazing
  over the face): spurious, matters for open sheets (panels) cut edge-on by the grid. To treat with the surface waves.

Edge-lobe criterion redefined (user 3 Dec 2026, fidelity review point 3), s3_checks.py plate_in_plane (diamonds and
triangle): (1) core = half-power half-width asin(1.392 lambda / (2 pi L)) of each edge lobe, HH |gap| <=
checks.s3_diamond_tol_db (2 dB); (2) flanks = between the core and the first null, points no more than
checks.s3_lobe_flank_db (10 dB) below the lobe peak (MoM), |gap| <= checks.s3_lobe_flank_tol_db (4 dB); deeper flanks,
nulls, VV, tips documented. Replayed on the 67.5 deg diamond values of checks.md (MoM cache not on this PC): cores
1.65 / 1.79 / 1.67 / 1.67 dB, flanks 3.52 / 2.28 / 2.18 / 2.18 dB (S / C / X / Ku): both pass (the whole-lobe criterion
failed at 7 to 21 dB). The same core window becomes the traveling-wave criterion 7 (lobe non-regression).

Material aluminium renamed generic_metal (user 3 Dec 2026: it stands for any metal); the older notes above keep the old name.

Second shapes for the traveling waves, MoM run on this PC 3 Dec 2026 (s3_checks.py --tw-only, band by band, MoM
saved every 5 directions; caches mom_cache_diamond45_<band> / mom_cache_triangle_<band>, 2821 unknowns for the
diamond in S, ~16-40 min per shape and band; report out/_common/S3/checks_tw.md). Engine as is (no traveling wave),
HH, lobe cores / flanks / median gap within 20 deg of the tips:
  diamond 45 deg: S 3.40 / 16.97 / 5.95, C 2.51 / 23.66 / 6.92, X and Ku 2.58 / 11.57 / 6.59 dB: FAILS the cores; the
    MoM shows no edge lobe at 45 / 135 deg (flat ~-18.5 to -19 dBsm over 36-54 deg in S) where the engine gives the
    clean lobe of one edge (peak L^2 / pi = -15.43 dBsm, 3.4 dB high, flanks far too low). At 45 deg the lit edge has a
    parallel edge across the plate and the two other edges lie along the line of sight (strongest traveling waves):
    the missing mechanisms fill the lobe. Tips median only 6-7 dB (the 90 deg corners).
  triangle 60 deg: S 0.44 / 1.85 / 16.30, C 0.35 / 0.79 / 16.83, X and Ku 0.08 / 0.28 / 16.44 dB: cores and flanks
    pass, tips 16-17 dB low (traveling waves missing).
X and Ku give the same numbers (same electrical size, 5 lambda). Next: the per-edge traveling-wave form with the C of
the 67.5 deg diamond on these two shapes (numpy), then decide the model.
Triangle apex 60 deg validated (user 3 Dec 2026). gold_canopy 10 ohm/sq validated (user 3 Dec 2026).

Per-edge traveling-wave form judged on the second shapes (diagnostics/tw_second_shapes.py, 3 Dec 2026; numpy edges =
engine to 0.00 dB in the plate plane; C fitted on the 67.5 deg diamond S tips zone: |C| 0.170, phase -93 deg; tips
zone = within 20 deg of nose / tail outside the edge lobes; cores / flanks with the new criteria), engine -> + TW:
  diamond 67.5: tips 20.2 / 19.6 / 15.8 -> 1.2 / 2.9 / 3.3 dB (S / C / X-Ku), but cores 1.65-1.79 -> 2.6 / 3.0 / 4.2 dB.
  diamond 45: tips 5.9 / 6.9 / 6.6 -> 8.2 / 7.2 / 9.6 (WORSE), flanks 17.0 / 23.7 / 11.6 -> 1.6 / 3.3 / 4.1, cores
    unchanged 2.5-3.4 (the core excess is not a traveling-wave matter).
  triangle 60: tips 11.4 / 11.9 / 14.0 -> 5.2 / 4.3 / 3.2, but cores 0.08-0.45 -> 8.5 / 8.8 / 4.0 dB.
  Best C per shape and band for the tips: |C| 0.04-0.24, phase 0-345 deg with no pattern (diamond 67.5: 262 / 255 /
  202; diamond 45: 345 / 15 / 158; triangle: 217 / 15 / 0).
Verdict: the per-edge form with one C does NOT generalise (worse on the 45 deg diamond, ruins the cores of two shapes,
its best C wanders). Its launch / reflection at the edge ends with a fixed C ignores the corner geometry.

Michaeli fringe EECs (MEC), prototype 3 Dec 2026 (user's go on framing points 1-8): diagnostics/mec_proto.py
(untruncated fringe EECs of Michaeli as quoted by P. M. Johansen, IEEE TAP 44(7) 1996 pp. 990-991, eqs (1), (4)-(8),
face B by the substitution beta0 -> pi - beta0, beta -> pi - beta, phi0 -> N pi - phi0, phi -> N pi - phi), and
diagnostics/mec_shapes.py. Check (a) Keller cone, N 1.25-2, phi 10-179 deg: MEC = the engine's Keller - PO to 0.000 dB
and 0.0 deg (signs, normalisation, face B right). Check (b) the three plates cut in their own plane (grazing both faces,
MEC averaged just above / below the plane), cores / flanks / tips median, Keller -> MEC:
  diamond 67.5: 1.65-1.79 / 2.2-3.5 / 15.8-20.2 -> 1.68-1.88 / 2.3-3.8 / 23.5-26.5 (tips worse)
  diamond 45: cores unchanged 2.5-3.4, flanks a little worse, tips 5.9-6.9 -> 8.9-9.1
  triangle 60: cores / flanks unchanged, tips 11.4-14.0 -> 14.9-16.9
  Far edges (seen across the plate) add nothing (grazing soft term = 0). The square plates of item 1 are cut in a
  principal plane, i.e. on the Keller cone of the edges that count: MEC = engine there by construction.
Verdict: MEC is right where Keller - PO is right and lower off the cone; it does not fill the tips nor explain the 45
deg diamond. The missing part in the plate plane is not a first-order local edge term (traveling / surface waves,
edge-edge interactions at grazing). MEC could only gain off the cone without grazing (non-principal cuts), not
covered by any MoM yet.

MEC judged where it could win (diagnostics/mec_plate_diag.py, 3 Dec 2026; square plate, DIAGONAL cut 0-90 deg by 1 deg,
MoM caches mom_cache_plate_diag_S / _C, 2821 / 4961 unknowns, 21 / 29 min), engine / + MEC, gap to the MoM (dB):
  S: specular 0.64 / - (HH), 0.33 (VV); off-specular <= 70 deg median HH 5.17 / 6.62, VV 4.42 / 5.55; max HH 38.6 /
     24.1, VV 16.5 / 15.6; grazing median HH 5.4 / 8.4, VV 5.8 / 5.5.
  C: specular 0.51 (HH), 0.29 (VV); off median HH 4.90 / 6.90, VV 11.14 / 10.72; max HH 17.0 / 28.4, VV 34.1 / 28.7;
     grazing median HH 8.8 / 12.6, VV 9.8 / 7.6.
  (MEC infinite at the exact normal, 0 deg: a removable 0 / 0 not handled by the prototype.)
Verdict: MEC dropped (no gain off the cone either). New finding: in a non-principal cut the ENGINE itself fails item 1
(off-specular medians 4.4-11 dB against 1.5) and is 8-20 dB LOW beyond ~35-50 deg, where the radar looks at a
corner of the plate: the same deficit as at the diamond tips, out of the plate plane. The square plates of item 1,
cut in a principal plane, hid it.

Work 3, where is the missing field (diagnostics/fringe_zones.py, 3 Dec 2026, S band, MoM current minus PO radiated by
zone: corners within 0.5 lambda of a vertex, edges within 0.25 lambda of an edge, interior), HH, dBsm, MoM / engine /
corners / edges / interior:
  diamond 67.5 at 0 deg (nose): -24.6 / -34.3 / -39.4 / -25.3 / -39.4 -> along the edges; at 10 deg: -19.7 / -52.1 /
    -29.3 / -25.6 / -30.8 -> edges first, the three zones add up in phase.
  triangle 60 at 0 deg: -14.7 / -38.3 / -23.4 / -17.7 / -25.5 -> edges; at 10 deg: -18.3 / -34.1 / -21.1 / -28.3 /
    -33.2 -> corners; at 170 deg (base): -39.0 / -43.2, zones ~-22 each that cancel.
  In the plate plane the MoM VV is exactly 0 and the engine gives -15 to -47 dBsm: the spurious grazing VV (error 4),
  quantified.
  Square plate diagonal cut: the projected PO current does not match the engine's PO well (one factor, ratio spread
  0.25-1.19), so its zone split is not reliable; the hint (at 60 deg HH the corners lead, -17.0 dBsm) needs checking.
Reading: the missing field sits mostly in the strip along the edges, with the corners leading near some tips; the
next look is the current along one edge (amplitude and phase versus position: traveling-wave growth, standing-wave
period lambda / (1 - cos th), reflection at the corner).

Current along the edges (diagnostics/edge_current.py, 3 Dec 2026, S, in-plane HH, MoM current on the elements within
0.25 lambda of each edge, fitted as a exp(jk (u.t) s) driven + b free wave p1 -> p2 + c free wave p2 -> p1): on the
edges lit from the nose the free wave running BACK toward the radar from the far end dominates (|c| / |a| 3.1-5.2 on
the diamond at 0 deg, 4.6 at 10 deg; triangle 2.1-4.1), larger than the forward one (|b| / |a| 0.6-1.3): it is
launched at the far corner, not only reflected (a reflection could not exceed the forward wave). Current grows from
the nose corner along the first edges. Fit residual 0.3-0.7 (the three-wave form is rough).
Far-end launch form (diagnostics/tw_far_launch.py): S_tw = C sin th exp(2jk u.Pr) (1 - exp(-jkL(1 - cos th))) /
(jk (1 - cos th)), one C fitted on the 67.5 deg diamond S (|C| 0.184, phase 302 deg): tips 20.2 / 19.6 / 15.8 -> 1.3 /
4.6 / 4.1 (diamond 67.5), 5.9-6.9 -> 10.0 / 8.5 / 6.0 (diamond 45, worse in S / C), 11.4-14.0 -> 2.6 / 3.6 / 2.1
(triangle, better than the near-end form); cores degraded on the diamond 67.5 (to 4.0) and the triangle (to 5.8);
best C per case: |C| ~0.18 diamond 67.5, ~0.045 diamond 45, ~0.21 triangle, phase wandering with the plate size
(308 / 262 / 68 deg at 3 / 4 / 5 lambda). Neither form with one constant generalises; the launch strength depends on
the corner (45 deg diamond ~4x weaker) and the phase on the size: further fits on three shapes would be overfitting.

Decisions 3 Dec 2026 (user): angular step 0.25 deg by default (angles.grid_deg), 1 deg kept for F-117A,
F-117A_original, CYL_D25_L100, CYL_D50_L100 (models.grid_deg); runs one satellite and one band at a time. Work 3
(quiet sectors) closed as a documented limit (README, Planned work); MEC dropped. Next: spurious in-plane VV of
sheets, materials gfrp / ir_mirror, check of the 0.25 deg step on FR Ku (fine sweep around its strongest peaks).

Spurious grazing return of sheets (diagnostics/sheet_grazing.py, 3 Dec 2026): square plate of item 1, HH = E normal to
the plate (hard), principal cut: MoM 75 / 80 / 85 deg = -15.1 / -21.8 / -33.8 dBsm (S), the same law in every band
(-6.2 to -6.8 dB from 15 to 10 deg of grazing, -11.8 to -12.0 dB from 10 to 5 deg: power ~ sin^4 psi), exactly 0
edge-on; engine flat (-15.4 / -15.3 / -15.4 in S, 6-18 dB high at 80-85 deg), its edge-on 0 only by an exact
cancellation of the near and far edges (no such cancellation for non-parallel edges: the -15 to -47 dBsm in-plane VV
of the diamonds and the triangle). The far edge (seen across the sheet from its face, Keller hard f_h -> -1) carries
the excess: removing it gives -33.0 / -36.1 / -42.3 (S), now too low by 4-18 dB. MoM amplitude relative to one edge
(L^2 / pi) at 5 deg: 0.12 / 0.16 / 0.19 / 0.19 at 3 / 4 / 5 / 5 lambda, i.e. ~ proportional to k L sin^2 psi (an
observation on one shape, not a law yet). Missing: the transition of the far edge, lit only by the wave grazing past
the near edge.

Prototype 1 (diagnostics/sheet_grazing.py, 3 Dec 2026): far-edge hard term x T(x)^2 (half-plane transition of the
near edge, x = sqrt(2 k w) sin(psi / 2)). 70-75 deg within 0.0-2.2 dB of the MoM; 80 deg 1.4-2.6 dB low or high;
85 deg still 7.8-10.6 dB high (S -23.2 vs -33.8); edge-on broken: -17.9 / -21.5 / -24.0 / -27.5 dBsm instead of 0
(the old exact near / far cancellation is lost). Ad hoc factors min(1, 2 x^2) and 1 - exp(-2 x^2): same picture.
Reason: edge-on with E normal to a sheet the incident wave already meets the boundary condition (no current at all),
so the NEAR edge term must vanish too; a far-edge-only factor cannot give 0. Next: uniform (UTD, Kouyoumjian-Pathak)
coefficients on both edges of thin sheets, where the shadow and reflection boundaries close onto the sheet plane.

Prototype 2 (same script, second table, 3 Dec 2026): engine double diffraction left out, total = PO + near edges +
far edges x G(x). Gap to the MoM, 75-90 deg, worst per band S / C / X / Ku:
  engine as is            18.4 / 16.1 / 14.4 / 14.4 dB (85 deg); 0 edge-on only by cancellation
  G = (2T - 1)^2          3.3 / 9.8 / 7.0 / 7.0 dB (80-85 deg, too low); edge-on 0 exactly
  G = min(1, 2 x^2)       2.2-3.6 dB in every band (85 deg 3.6 dB high in all four); edge-on 0; ad hoc
  at 70 deg every variant loses 3-7 dB: the engine double diffraction is real there (keep it away from grazing).
The near edges alone are -30 to -52 dBsm (they already vanish edge-on: Keller half-plane hard 1 - 1 / cos psi).
min(1, 2 x^2) amounts to amplitude ~ k w psi^2, the law seen on the MoM; one shape only, not adopted.
Literature on RCS codes (3 Dec 2026): Xpatch-type SBR codes, HFSS SBR+, CST asymptotic, Feko RL-GO, SE-RAY-RCS (Oktal-SE),
RAPPORT (TNO): PO-SBR for surfaces + PTD / equivalent edge currents (Michaeli in SE-RAY-RCS, ILDC) for edges;
SBR+ adds UTD diffracted rays traced through the bounces and creeping waves; MoM / MLFMM for references and small
parts. NASA plate studies (GTD, PO/PTD equivalent currents): good against MoM except near and at grazing, where
second / third order diffraction and corner terms are needed. No vendor documents a grazing-sheet fix.

Prototype 3, two-face model (diagnostics/two_face.py, checks two_face_checks.py, 3 Dec 2026): behind the entry
edge the half-plane field is 2u T(x) on the lit face and 2u (1 - T(x)) on the other; the sheet current follows
2u (2T - 1), 0 edge-on for the p component (E in the plane of incidence). Model: PO p current x (2T - 1), far edges
p-p x (2T - 1)^2, p-s / s-p x (2T - 1), s-s as is, near edges as is, engine double diffraction without its p-p part.
Gaps to the MoM, median / max dB, zones 0-50 | 50-70 | 70-85 deg:
  square principal HH (p), 4 bands: 70-85 max 6.5 / 3.8 / 1.9 / 1.9 -> 3.3 / 2.9 / 2.7 / 2.7; edge-on exactly 0;
    0-50 max 2.1 -> 5.1 (S), 2.2 -> 3.8 (C): the PO weight near the entry edge counts again what the near-edge
    fringe term already holds (double count away from grazing)
  in-plane VV of the three shapes: exactly 0, as the MoM (engine -15 to -47 dBsm)
  diagonal cut HH (s): unchanged or slightly better (C 50-70 max 17.0 -> 10.9)
  diagonal cut VV (p): worse, 50-70 median 9.1 -> 13.2 (S), 12.9 -> 18.0 (C); 70-85 median 5.9 -> 22.7 (S),
    10.0 -> 15.1 (C): there the engine is already too low (the corner / back-running wave field of work 3) and the
    model takes away more. Not adoptable as is.

Work 1 check, FR Ku at 0.25 deg (diagnostics/peak_check.py, report out/FR/S3/FR_peak_check_Ku.md, 3 Dec 2026): 20
strongest local maxima of the stored S3 (5.2-7.5 dBsm at 15 GHz), 0.75 x 0.75 deg windows at 0.025 deg, same
engines (19 220 directions, 148 s). The run reproduces the stage at the grid nodes (median 0.02 dB, 95 % 0.45 HH /
0.66 VV). Sampling loss of the 0.25 deg grid: centre f median 0.13 dB, max 0.44 dB; over the 11 frequencies median
0.17, max 0.35 dB. Criterion ~1.5 dB met: work 1 closed for FR Ku (the other satellites / S band: same step, wider
lobes in S; to be repeated when they are rerun if wanted).
Work 1 closed by the user with the caveat (other satellites, weaker multiple-bounce peaks), to be taken up again
at the end of the development (3 Dec 2026).

Choice 3 Dec 2026 (user): work on sheets, option A tried with one control (two_face_checks.py, thresholds x0 0.5 / 1 / 1.5 / 2 shown, the value to be set by the user).

Option A control (two_face_checks.py, 3 Dec 2026): two-face model only where x_c = sqrt(2 k D) sin(psi / 2) <= x0
(D = sheet extent along the in-plane travel). Points below the MoM max + checks.s3_null_db are left out of the zone
statistics (the principal-cut 85 deg points among them).
  x0 = 0.5: every zone statistic equal to the engine's (no regression anywhere); edge-on exactly 0; in-plane VV of the
    three shapes exactly 0; principal cut 85 deg (x 0.27-0.34) -34.8 / -36.3 / -37.2 / -40.7 dBsm against the MoM
    -33.8 / -35.0 / -35.7 / -39.3 (engine -15.4 / -19.0 / -21.3 / -24.9); 80 deg (x 0.53-0.69) left to the engine
    (S 6.5 dB high).
  x0 = 1: principal 70-85 max S 6.47 -> 3.02 dB, C 3.78 -> 2.90; diagonal VV 70-85 median S 5.9 -> 15.1, C 10.0 -> 12.1
    (regression).
  x0 = 1.5, 2: as the model everywhere in 70-85 (diagonal VV regression 15-23 dB median).
  A hard threshold leaves a jump at x = x0 (far-edge p-p factor |2T - 1|^2 ~ 0.3 at x = 0.5, about -5 dB).

Sheets near grazing closed by the user 3 Dec 2026 as option B (documented limit, README), option A kept for a possible later development.

Materials, values one by one (user 3 Dec 2026, order ram_generic, gfrp, ir_mirror; reflection = band means at
normal incidence S / C / X / Ku, 41 points per band, ser.materials):
- ram_generic: kept as is (1.5 mm, eps 10 - j1, Debye chi0 15, fr 1 GHz: -8.5 / -10.7 / -12.7 / -9.6 dB; mu_r
  1.15 - j1.49 at 10 GHz, Materiaux_SER.xlsx mu'' ~1-2). Variants shown: 1 / 2 mm, eps 12 - j1.2 (xlsx) / 7 - j0.5,
  chi0 8 / 25, fr 0.5 / 2 GHz.
- gfrp: dielectric half-space (opaque -8.9 dB) -> slab 2 mm, eps 4.5 - j0.07 (status V): reflection -13.4 / -8.3 /
  -5.5 / -4.2 dB, transmission -0.2 / -0.8 / -1.6 / -2.2 dB. Used only on FR (0.407 m2, 20 % of the area): what lies
  behind those faces now shows through. Variants shown: 1 / 3 / 5 mm, on metal (~0 dB), eps 4.2 - j0.06 / 4.8 - j0.1.
- ir_mirror: resistive sheet kept, 0.25 -> 0.5 ohm/sq (real 100 nm film, 1.5-2x the bulk): reflection -0.023 dB,
  transmission ~ -52 dB (under BRANCH_MIN: opaque in practice).
FR S1-S3 out of date (material values in the stamps), not rerun; F-117A unaffected (ram_generic, gold_canopy only).

FR recomputed by the user 3 Dec 2026 (S0-S3, bands S and Ku, 34.4 min S3, materials after the reassignment c_sic /
cfrp and the values above). S3 band-center medians (dBsm): S HH -11.1 / VV -10.8 / HV -22.6, Ku HH -11.0 / VV -11.0 /
HV -24.3 (Ku before: -11.8 / -11.7 / -26.4). gfrp edges at Ku now |w|^2 -4.2 dB (was -8.9 dB with the half-space).
C and X not computed.

FR materials validated (user 3 Dec 2026, point 5 of the FR weaknesses review): carbon_carbon conducting half-space
2e4 S/m (normal reflection -0.04 / -0.05 / -0.07 / -0.08 dB S / C / X / Ku, TM 80 deg Ku -0.46 dB) and c_sic conducting
half-space 5e3 S/m (-0.07 / -0.10 / -0.13 / -0.16 dB, TM 80 deg Ku -0.91 dB), both values kept (D -> V); variants shown:
PEC, C/C 5e3 / 1e4 / 5e4, C/SiC 1e3 / 2e3 / 1e4 S/m. Values unchanged: stamps and FR results unaffected. Every material
used on FR is now V.

FR controls (user 3 Dec 2026, run in parallel with the FR S-C-X-Ku recompute; report Working_notes/FR_s2_controls.md,
script diagnostics/s2_controls.py, peak check out/FR/S3/FR_peak_check_S.md):
- 0.25 deg step in S: 20 strongest peaks, fine 0.025 deg windows: sampling loss median 0.21 dB, max 0.34 dB (centre f),
  0.50 dB (all f); reproduction of the stage 0.07 dB median. Step kept for S (Ku: max 0.44 dB).
- S2 settings, 3000 uniform directions + 30 peaks per band, against the base (rays S 20 / Ku 10 per lambda, 3
  bounces, 2 crossings, branch 0.03): mean power changes <= 0.03 dB (rays x2), <= 0.1 dB (4 or 5 bounces), <= 0.04 dB
  (4 crossings), <= 0.2 dB (deep: 5 bounces, 4 crossings, branch 0.01); HH / VV peaks within -0.4 / +0.4 dB (rays x2)
  and -0.35 / +0.7 dB (bounces, deep). Power by bounce order Ku 56 / 31 / 7.4 / 3.1 / 1.5 % (S 70 / 24 / 4.3 / 1.5 /
  0.5 %). Per-direction |d| median 0.5-0.9 dB, 95 % 3-6 dB (HV 1.5-2.4 / 9-11 dB): interference reshuffling, not a bias.
  Conclusion: Ku ray density converged at 10 per lambda, 3 bounces and 2 crossings enough behind the gfrp slab;
  settings kept. HV is the least stable output (deep: HV at the copolar peaks +4 dB median, from low values).

FR small parts (point 9, 3 Dec 2026, mesh analysis only): FR is 0.36 x 0.36 x 1.21 m, 2.09 m2, 67 connected parts. Main
body (ram_generic, 1.0 m2) ka 7.5 at 2 GHz (radius 0.18 m), 15 at 4 GHz, 56 at 15 GHz; second and third bodies ka 5.4
and 3.3 at 2 GHz; four carbon_carbon nozzles 0.11-0.15 m (ka 2-3 at 2 GHz); fins and small parts (gfrp 5 mm plates,
ram_generic rods 23 mm, C/C parts 2-5 cm) ka 0.1-3 at 2 GHz. 66 of the 67 parts (52 % of the area) below ka 10 at 2 GHz.
In S band FR is at the low end of the optical region (body) and resonant for its parts: PO / SBR / fringe are
approximate there (creeping waves, resonances of nozzles and fins), damped on the body by the RAM. In Ku every part
but the fins and the smallest parts is above ka 10. Full MoM of FR (PEC) feasible at 2 GHz only: lambda/8 ~20 600
unknowns, 6.8 GB dense (PC 61.6 GB); 3 GHz ~46 000 unknowns, 34 GB; 4 GHz out of reach without a fast solver.

Point 2, edges of non-metal faces (user 3 Dec 2026). Reference built: MoM of a resistive sheet (EFIE + R_s times the
Gram matrix of RWG, factor +1 found among 1, -1, j, -j: normal incidence 0.505 / 0.660 for the sheet theory 0.500 /
0.653), diagnostics/sheet_edge_mom.py. Square plates of checks.s3_mom_plates, principal cut, S and Ku, R_s 100 and 377.
Median |gap| off specular (HH / VV, mean of the 4 cases): PO alone 1.86 / 2.46 dB; S3 today (PEC fringe x rho) 3.15 /
3.04 dB (+10 to +40 dB far from the normal: a resistive sheet has no singular edge current, its edge diffracts far
less); per-face kernel (Luebbers / Burnside-Burgener heuristic, r of each face at its incidence, incident-boundary
term x (1 - T) or x rho) no better (2.2-4.1 dB): removed (user). Fringe x rho^p: p = 2 best, 1.43 / 0.98 dB (p 1.5:
2.03 / 1.31, p 3: 1.23 / 1.29). User: w = rho^2 for the transparent types (slab, resistive_sheet), rho kept for the
opaque ones (RAM on metal keeps a singular edge current, not covered by this reference); to be checked first on the
thin-layer sheet of the gfrp in S (R_s = 17 + 856j ohm, bempp convention) and R_s 50, then coded and FR S3 rerun.
Check done (S, median / max |gap| off specular, HH and VV; current = rho, rho2 = rho^2):
  R_s 50: PO 4.50 / 4.76, rho 2.25 / 2.00, rho^2 1.63 / 0.56 dB.  R_s 100: rho 2.83 / 2.83, rho^2 1.30 / 0.70.
  R_s 377: rho 4.66 / 4.59, rho^2 1.73 / 1.01.  gfrp thin-layer sheet: rho 3.62 / 3.08, rho^2 1.65 / 1.27 dB
  (the model keeps the gfrp slab; MoM / PEC at normal incidence 0.044 - 0.210j, model 0.074 + 0.198j: same modulus,
  conjugate phase from the e^-iwt convention of bempp). rho^2 better in every case: coded 3 Dec 2026,
  physics.edge_rho_power = {transparent 2, opaque 1} (ser.materials.edge_q / edge_weight; s3_edges report text);
  the stamp of S3 takes it only for models holding a material whose p is not 1 (FR: yes, gfrp / ir_mirror... ->
  FR S3 out of date; models without transparent faces stay current). gfrp |w|^2 at S -13.5 -> -27.0 dB, Ku -4.2 ->
  -8.3 dB; ir_mirror -0.05 dB (rho ~ 1, unchanged). FR S3 to rerun when the user decides. Doc ser_model.tex updated.

Points 4 and 9, one part of FR against the MoM (user 3 Dec 2026: one part rather than the whole FR, whose MoM mesh no
tool here could make; diagnostics/part_mom.py): carbon_carbon nozzle (part 3, 0.11 x 0.15 x 0.15 m, PEC), cut 0-180 deg
about its axis by 2 deg, model S2 + S3 on the S0 mesh, MoM on a gmsh remesh at lambda / 10.
  S 3 GHz (ka 4.9, 2137 unknowns): median |gap| HH 3.7 / VV 3.3 dB, mean over the cut -2.2 / -1.3 dB (model low).
  C 6 GHz (ka 9.7, 7334): 2.5 / 3.7 dB, mean +0.6 / +0.7 dB.  X 10 GHz (ka 16.2, 19995): 4.3 / 3.2 dB, mean +0.6 / +1.3.
  Per sector: worst in the bell (150-180 deg, cavity) HH 6.3-6.5 dB; smoothed over 10 deg 1.6-3.3 dB.
Reading: the mean level is right within ~1 dB from C up (2 dB low in S, resonant part); direction by direction the
model is 3-4 dB off at every ka here (interferences of the bell cavity and the edges, beyond SBR + first-order edges;
part of it may be the small geometry difference between the remesh and the S0 mesh). The radar uses the levels, not
the exact lobes: tables of a resonant part good to ~1-2 dB in mean, not in detail.

## HANDOVER 4 Dec 2026 (night run on the main PC, for the other PC)

Full FR run by the user (run_all --only S0,S1,S2,S3, bands S / C / X / Ku, edge weights rho^p), 00:11 -> 03:05:
S0 4 s, S1 705 s, S2 5324 s (S 621 / C 621 / X 1206 / Ku 2249), S3 4250 s (S 714 / C 846 / X 999 / Ku 1216), images
159 s. Then diagnostics/post_run.py (analyses, commit 822a3ad, pushed): reports out/FR/S*/FR_S*.md, analyses
Documentation/Working_notes/FR_post_run.md, FR_sheet_weight.md, log FR_post_run.log, 1 deg extract
Documentation/Working_notes/data/FR_S2_S3_1deg.npz (14 MB). The .npz results themselves (FR_S2.npz 6 GB...) are NOT
in git: on the other PC, either rerun FR (about 3 h) or work from the 1 deg extract.

Extract keys (band = S, C, X, Ku; pol = HH, VV, HV; band centre): S2_<band>_<pol>, Se_<band>_<pol> (edges: first-order
fringe + double diffraction), Sdd_<band>_<pol> (double diffraction alone), complex64 amplitudes (sqrt m2); P2b_ /
P3b_<band>_<pol>_dbsm band-mean power (float16, dBsm); az_deg, el_deg, f_<band>_hz. S3 total = S2 + Se.

1. Edge weights: CHECKED. Every class of the new FR_S3.md equals rho^p (48 classes, 4 bands); gfrp S -13.49 ->
   -26.97 dB, C -16.61, X -10.87, Ku -8.30 dB; gold_canopy -0.90 dB (rho^2 of a near-metal sheet); ram_generic
   (opaque, p = 1) unchanged, -8.6 / -10.7 dB S / C. Point 2 CLOSED.

2. Point 8 (HV of S3 vs S2), solid-angle weighted medians at the band centre (dBsm):
     band  S2 HV   S3 HV   S3-S2   edges HV   edges > S2 (share)   co-pol S3-S2
     S     -26.9   -22.8   +4.1    -25.6      45 %                 +0.4
     C     -25.9   -24.8   +1.1    -30.4      26 %                 +0.2
     X     -26.2   -24.9   +1.4    -31.2      24 %                 +0.1 / +0.2
     Ku    -25.5   -24.6   +0.9    -33.3      16 %                 +0.1
   Before (rho on gfrp): S HV -22.6, Ku -24.3: rho^2 on the gfrp edges changed HV by only 0.2-0.3 dB. So the edge
   cross-pol does NOT come from the gfrp: it comes from the opaque edges, ram_generic (76.0 m, |w|^2 -8.6 dB in S) and
   carbon_carbon (10.5 m, ~0 dB). Double diffraction negligible (-60 to -77 dBsm). The edge HV falls with frequency
   (-25.6 -> -33.3) as expected of a fringe term (~lambda), the S2 HV stays ~-26: the +4 dB of S3 in S is a
   low-frequency edge effect on FR's small resonant parts (point 9: 66 of 67 parts below ka 10 at 2 GHz).
   Open question: is the edge HV right? Keller-PO fringe pieces off the edge normal are approximate (review
   'assumed approximations', point 3 of the review), and HV is the least stable output (S2 controls).
   NEXT for point 8 (other PC, no full rerun needed):
   a. HV of the nozzle against its MoM (diagnostics/part_mom.py, MoM results cached on the main PC only: to recompute
      on the other PC, S ~min, X longer; the HV columns are to be added if part_mom only prints HH / VV today: it does);
   b. split the edge HV by material class: EdgeEngine on CPU per class (as sheet_weight.py
      does per group), S band, to confirm ram_generic vs carbon_carbon;
   c. if a reference is wanted for the fringe cross-pol: MoM of a tilted plate / diamond (sheet_edge_mom.py, PEC) off
      the principal cuts (the square-plate principal cuts give HV = 0 by symmetry, no use).
   Decision for the user then: keep (documented: HV in S +4 dB from edges, uncertain), or weight it down.

3. Point 7 (open sheet edges near grazing), 1 deg grid, 4 bands, change of the total if the at-risk fringe were 10 dB
   too high; share of the sphere > 1 dB (HH / VV / HV) and 95 % percentile:
     S  1.0 / 0.8 / 3.0 %   (0.34 / 0.34 / 0.72 dB)
     C  0.4 / 0.3 / 1.9 %   (0.16 / 0.16 / 0.49 dB)
     X  0.1 / 0.1 / 0.4 %   (0.09 / 0.09 / 0.22 dB)
     Ku 0.1 / 0.1 / 0.6 %   (0.09 / 0.08 / 0.24 dB)
   Max 3-27 dB in isolated directions (nulls of the total). rho and rho^p give the same figures: the open edges of FR
   are mostly ram_generic (10.3 m) and carbon_carbon (3.2 m); the gfrp open edges (4.5 m) are at -27 dB in S. The
   grazing criterion covers 100 % of the sphere (1159 edge groups, curved rims), so these are upper bounds.
   Dry run (10 deg, S, old S3) said HV 8.5 % > 1 dB: the 1 deg run gives 3.0 %. RECOMMENDATION: leave point 7 as the
   documented limit (option B, already in the README) for FR; nothing to develop. CLOSED by the user 4 Dec 2026
   (FR figures added to the README).

4. Still open in the review: 4 (whole FR vs MoM: needs pymeshlab for a usable MoM mesh), 10 and 11 (traveling waves,
   edge-lobe nulls; small impact on FR). Later: 0.25 deg check on the other satellites when recomputed;
   truth-table integration (el / az tables).

5. To check by the user in the GUI (not checked on screen yet): scale bar no longer cut on the left (preview,
   materials editor, 3D view), Perspective / Parallel button in the materials editor, stage picker S0-S3 (invalid
   combinations refused, "Recompute selected models" = ticked stages only), date in each stage cell.

Code state: 6e561e9, 6bb203c, 3c636fc, 27169ee, 822a3ad all pushed; nothing pending on the main PC apart from the
untracked Documentation/Working_notes/FR_post_run.out (stdout of post_run, not to commit).

## STATE 4 Dec 2026, late morning (other PC)

- Point 7 CLOSED by the user (documented limit, option B; FR figures added to the README, Known limit "zero-thickness
  sheets near grazing").
- Point 8b framed and validated by the user (all values as proposed, GPU): diagnostics/edge_hv_classes.py, CODED, NOT RUN
  yet (the user shuts the machine down; to be launched in ~2 h, with the user's OK at that time). Band S only, band
  centre 3.000 GHz, the 1 deg grid of data/FR_S2_S3_1deg.npz (65 160 directions), the 12 classes (groups) of the S3
  report without further merging, first-order fringe only (double diffraction left out, it stays in S3), class
  "dominant" in a direction when it carries > 50 % of the HV power of the weighted classes (incoherent shares). Output
  Documentation/Working_notes/FR_edge_hv_classes.md (+ _progress.txt): (1) consistency of the sum of the weighted classes
  with the stored first-order edges (Se - Sdd of the extract; expected ~1e-3, else the S0 mesh / materials of this PC
  differ from the main PC's), (2) per class: length, |w|^2, HH / VV / HV medians, share of the sphere where it dominates
  the edge HV, (3) S3 HV without each class (S3 - w_c S_c): median, change of the median, share |change| > 1 dB.
  Command: python diagnostics/edge_hv_classes.py FR S   (add other bands as "S,C,X,Ku"; --cpu for the CPU).
  HV = S[..., 0, 1] as in the extract (receive H, transmit V).
- This PC's out/FR/S2|S3 npz predate the 4 Dec night run (3 Dec 15:52, S / Ku, edge weights rho): work from the
  1 deg extract, or rerun FR from the GUI (~3 h).
- Next after 8b: 8a (nozzle HV vs MoM, diagnostics/part_mom.py, HV columns to add; MoM cache on the main PC only),
  then the user's decision on the edge HV (keep, documented as uncertain, or weight it down).

## STATE 4 Dec 2026, afternoon (main PC)

- Point 8b RUN (diagnostics/edge_hv_classes.py FR S,C,X,Ku --sym, 132 s, GPU; report Documentation/Working_notes/FR_edge_hv_classes.md).
  Share of the sphere where a class dominates the edge HV: ram_generic 75 / 44 / 9 / 24 % (S / C / X / Ku),
  carbon_carbon 14 / 23 / 51 / 32 %; the other 10 classes ~0 (gfrp edges at -46.6 dBsm in S). S3 HV without
  ram_generic in S: -24.6 (-1.84 dB, still +2.2 above S2). The +4.1 dB of S3 HV in S is mostly ram_generic at low
  frequency; carbon_carbon takes over in X / Ku.
- The first consistency check failed (median 4 %, max 36 % instead of ~1e-3): cause found, the SYMMETRIES. S3 computes
  the representative directions only (16 068 of the 65 160 of the extract) and expands them; S0 accepts FR's symmetries
  on the surface distance, not on identical vertices, so the sharp edges / pieces differ side to side. Option --sym
  (expanded as S3): stored edges reproduced to 2e-8. Expanded vs direct, S3 total: medians unchanged (0.02-0.09 dB);
  > 1 dB on the upper half of the sphere HH / VV 1.9 / 1.2 % (S), <= 1.2 % (C-Ku), HV 12.2 / 9.5 / 5.2 / 6.3 %
  (S / C / X / Ku); HV > 3 dB on 7.3 / 6.1 / 3.8 / 4.2 % of the sphere.
- User decision (4 Dec 2026): option 1, documented as a known limit ("symmetries approximate on the edges", README
  Planned work), nothing to develop. Remedy kept in reserve: edges without symmetries on nearly symmetric models
  (~x4 on the S3 edges, ~+50 min per FR run, estimate).
- Next: point 8a (nozzle HV vs MoM, diagnostics/part_mom.py, HV columns to add; MoM cache on this PC), then the user's
  decision on the edge HV (keep, documented as uncertain, or weight it down).
- Point 8a RUN (4 Dec 2026, user away, "avance seul"): diagnostics/part_mom.py now prints HV (per angle: MoM / PO+bounces /
  full; summary: mean over the cut, HV below co-pol, medians). FR part 3 (carbon_carbon nozzle, PEC), cut through its
  axis, MoM from the 3 Dec cache (co-pol summary identical to 3 Dec). HV mean MoM / PO+bounces / full (dBsm):
  S -41.5 / -44.3 / -42.3, C -36.7 / -41.2 / -41.4, X -34.8 / -40.1 / -40.1; HV below co-pol MoM / model -28 / -27 (S),
  -25 / -30 (C), -24 / -30 (X). Reading: on the nozzle the model makes no spurious HV (within ~1-5 dB of the MoM's,
  model lower from C up); the nozzle edges add <= 2 dB of HV (S). But this cut contains the axis of a nearly
  axisymmetric part: a weak test of the fringe cross-pol, and the nozzle is not where FR's edge HV comes from.
  -> point 8c (PEC plates off the symmetry planes) is the real reference: diagnostics/edge_hv_mom.py.
- Point 8c RUN (4 Dec 2026, same afternoon): diagnostics/edge_hv_mom.py, PEC square (0.3 m, ka 9.4) and diamond (side
  0.3 m, swept 67.5 deg) in S (3 GHz), conical cuts theta 30 / 60 / 80 deg from the normal, phi 0-90 by 2 deg
  (proposed values, status D; 6 MoM rings ~4 min each, 24 min). Report Documentation/Working_notes/edge_hv_mom.md.
     plate    theta  mean HV MoM / full   MoM HV - co-pol   HV gap full - MoM (median)   co-pol median |gap| HH / VV
     square   30     -30.1 / -35.4        -10.3             -5.6                         2.6 / 2.0
     square   60     -27.9 / -36.7        -9.7              -8.4                         3.0 / 8.7
     square   80     -30.0 / -40.2        -5.1              -9.2                         7.1 / 3.3
     diamond  30     -27.5 / -31.8        -8.8              -4.6                         4.5 / 3.3
     diamond  60     -30.0 / -37.0        -8.9              -7.7                         6.2 / 8.5
     diamond  80     -31.3 / -46.2        -7.4              -14.8                        12.1 / 10.9
  PO alone gives no HV (-180 to -190 dBsm: a flat plate's PO has none); all of the model's HV is the edge fringe, and
  it is 5-15 dB BELOW the MoM, more so toward grazing; the strongest MoM HV (-20 to -25 dBsm near phi 4-8 deg, flank
  of the edge lobe) comes out ~12 dB low. Co-pol in the same off-plane sectors also low by 3-12 dB: the known limit
  "quiet sectors" (corner / guided waves, README); the MoM HV there likely comes from the same corner waves.
  READING for point 8: the edge HV of S3 is NOT an overestimate; if anything it is too low on isolated plates. The
  +4.1 dB of S3 HV in S on FR (ram_generic sheet edges) is not to be weighted down. Proposal to the user: keep the
  edge HV as computed, documented as "uncertain, likely underestimated off the edge normals (5-15 dB on PEC plates,
  S)"; no correction coded (it would need the corner / traveling waves that the quiet-sector work could not fit).
  Not done: other bands (C ~x4 unknowns, longer), thicker / non-PEC edges.
- User decision (4 Dec 2026): point 8 CLOSED, edge HV kept as computed, documented (README known limit "cross
  polarisation of the edges": uncertain, likely underestimated off the edge normals, 5-15 dB on PEC plates in S).
  Review still open: 4 (whole FR vs MoM, needs pymeshlab), 10 / 11 (traveling waves, edge-lobe nulls); GUI checks.

## STATE 4 Dec 2026, evening (other PC)

- Points 10 / 11 (traveling waves, edge-lobe nulls) measured on FR (framing a-f validated by the user: TW_DB 10 dB
  under L^2 / pi, cone 20 deg, straight edges >= 2 lambda, all materials weighted by |w|^2, 4 bands, EDGE_DB 10 dB;
  script values STRAIGHT_DEG 1 deg, NULL_DB 10 dB, validated): diagnostics/fr_edge_limits.py, CPU, 23 s, report
  Documentation/Working_notes/FR_edge_limits.md. FR: 30 445 mesh edges -> 27 503 straight lines, longest 0.20 m
  (same at 3 / 5 deg tolerance, so the chaining misses nothing); lines used S 0, C 12 (1.86 m), X 72, Ku 88 (6.98 m).
  Point 10 bound: band-mean HH / VV <= 0.2 dB, 0.00 % > 1 dB; centre HH / VV <= 0.15 % > 1 dB; HV centre 1.6 % (Ku),
  band mean 0.03 %. Point 11: edges counting (within 10 dB of S2) HH / VV 13-48 %, dominant in the band mean <= 1.2 %;
  surviving band-mean minima HH / VV 0.00 %, HV 0.3-0.6 %.
- User decision (4 Dec 2026): points 10 and 11 CLOSED, documented (README: FR weight under 'quiet sectors', new known
  limit 'edge-lobe flanks and nulls'). Large on long straight-edged stealth shapes (F-117A), not measured there.
- Question of the user (speed): a Rust rewrite gains nothing (kernels already compiled CUDA through Warp); RT cores
  (OptiX) would speed only the BVH traversal of wp.mesh_query_ray (software on CUDA cores): estimate x1.3-2 on S2,
  ~0 on S3, to be decided after a per-kernel profile of S2 (ask); AVX-512 absent on the i9-14900HX, AVX2 already in
  numpy, CPU parts small (S1 ~12 min of ~3 h on FR). Cheaper: zlib one-thread compression, overlap of images / CPU
  phases with the GPU in run_all.
- Review still open: 4 (whole FR vs MoM, needs pymeshlab); GUI checks.
- Fidelity synthesis and ways to tighten the margins (4 Dec 2026 evening): listed A-H in the README (Planned work,
  'Ways to tighten the error margins'), none explored. User: AT THE RESUMPTION ON THE OTHER PC (main PC), ask the user
  to launch B (whole FR vs MoM at 2 GHz, point 4): first explain purpose / inputs / outputs and ask the values
  (frequency 2 GHz, mesh lambda / 8 or / 10, cuts or directions, polarisations, material: PEC as part_mom.py or not),
  install pymeshlab (ask), build the closed MoM mesh of the 67 parts, then run with the user's OK.

## STATE 5 Dec 2026 (main PC)

- Local work on points 10 / 11 of the main PC (tw_nulls_impact.py) discarded by the user: the repo version (fr_edge_limits.py) is the reference.
- Way B (whole FR against the MoM, point 4), values validated by the user: 2 GHz; lambda / 10 reference + lambda / 8 convergence check;
  3 principal cuts at 0.5 deg + sphere at 5 deg; HH / VV / HV; PEC in the MoM and the model. pymeshlab installed
  (requirements.txt); on this Windows Store Python its plugins (booleans, alpha wrap) load only with
  os.add_dll_directory(<pymeshlab folder>) before the import (done in the scripts).
- Step 1, diagnostics/mom_mesh_check.py (FR_mom_mesh.md): the S0 mesh is 67 OPEN parts (6-656 boundary edges each, no
  sheet), 70 intersecting pairs, 68 in contact, 4 self-intersecting parts (body 3218 triangles): unusable as an EFIE
  surface. User choice: alpha wrap of the whole assembly (alpha 3 mm, offset 0.3 mm).
- Step 2, diagnostics/mom_wrap.py (FR_mom_wrap.md): wrap OK (1 component, 2-manifold, genus 0, no boundary; 22
  self-intersecting triangles; wrap -> S0 mean 0.37 mm, max 3.03 mm; area 1.81 m2 -> ~27 200 unknowns expected at
  lambda / 10, ~17 400 at lambda / 8). Isotropic remesh (pymeshlab, featuredeg 30, 10 iterations) NOT usable:
  66 804 / 59 103 unknowns (71 / 56 GB), median edge 7.7 / 6.5 mm instead of 15 / 18.7, min angle 0.1 deg, up to
  8-11 mm from the wrap (the 30 deg feature edges of the wrap pin the mesh). NEXT (to ask the user): two trials,
  pymeshlab featuredeg 60 + 20 iterations, and gmsh (classifySurfaces 40 deg, as part_mom.remesh); keep the one with
  ~27 000 unknowns at lambda / 10, min angle > ~15 deg, no self-intersection, < 1-2 mm from the wrap.
- FR_B materials (user, 5 Dec 2026): models/FR_B.materials.json written from FR.materials.json: the 44 299 polygons of
  FR found in FR_B (centroid and vertices within 5 um, nearest other polygon >= 14 um, 1.4 um export rounding at most),
  same counts per material; the 4 514 booster polygons (928 of them at the height of the FR base, z -0.55 to -0.48 m:
  adapter) left at generic_metal for the user to dress. FR_B results out of date. Offered: a reusable copy tool
  (tools/copy_materials.py), not written.
- Radar roadmap (app/Documentation/project/Roadmap.md, phase 6): margin for the RCS calculator error noted (user idea).
- User decision (5 Dec 2026, later): ALL the ways to tighten the margins (A-H, way B included) ABANDONED, ~2 dB error
  accepted; point 4 of the review closed on that ground; remesh trials not run; copy tool for the FR_B materials not
  wanted for now. README Planned work updated. Review: only the GUI checks left (done 4 Dec 2026 per the user).
- FR_B full run by the user (5 Dec 2026, S0-S3, 4 bands, 3.7 h). FR vs FR_B direction by direction (scratch script,
  not in the repo): FR stage identical (319 594 triangles, 1.4 um); booster z -1.55..-0.48 m, r 0.177 m, 1.59 m2 (RAM
  1.26 m2), its front 7 cm inside the FR skirt (closest vertex 2.9 mm, intersections not checked). Band-mean HH / VV,
  whole sphere +1.2 / +0.8 / +0.5 / +0.8 dB (S / C / X / Ku); broadside +1.3 to +2.8 dB (booster cylinder flash);
  nose identical to 0.1 dB. Numerical noise (nose cone 0-5 deg, booster unseen, ray grid shifted with the new
  centre): band means reproduce to +-0.3-0.6 dB (5-95 %), one frequency +-1.2-1.6 dB. HV still the weak point; RAM
  model weighs more on FR_B (2.39 m2 vs 1.13). Note: in the S3 npz S_<band> is already S2 + edges (Se not to be added).
- Images (user, 5 Dec 2026): one scale per object for every band, view and stage (polar cuts: one radius scale;
  bubbles: fixed framing, view.png_frame_margin 0.15, render 1300 x 1000), titles without the stage name. Pushed a4a8ea4.
- Name of the method (user, 5 Dec 2026): PO-SBR-FW (Physical Optics + Shooting and Bouncing Rays + Fringe Wave). README.
- F-117A run started by the user then cancelled (5 Dec 2026, 12:48): its S0 files restored from git, its entry in
  out/_common/stage_times.json put back (the FR_B times kept).
- VERSION 1.0.0 (user, 5 Dec 2026): the version of the first truth calculations of the global radar model. Compute code
  unchanged since 0.8.0 (last change 6bb203c, 4 Dec 00:07, before the FR run): FR and FR_B carried over to 1.0.0
  without recomputing (user's choice), tools/restamp.py (refuses a file whose stamp differs other than by the version;
  adds the key `restamp`). Their .md reports keep "0.8.0" (true: computed then). F-117A, US, US_B, CYL_*: 0.7.0, stale.
