# SER_CALCULATOR -- RCS of the satellite 3D models

Standalone tool computing the radar cross section (RCS) of the satellite models (`models/*.obj`) from 2 to 18 GHz, in
four sub-bands with their own ray grid (`frequencies.bands`: S 2-4, C 4-8, X 8-12, Ku 12-18 GHz, 11 frequencies each
at the centres of equal slices; user 2 Dec 2026). The radar of the app keeps its own bands (S 2.6-2.93, Ku 13.5-14.5
GHz in `../app/radar_system.toml`) and will read its frequency in the tables. Its tables are the **truth** of the targets: the radar's target classes
(`[targets.*]`) stay the designer's approximate models (user, 1 December 2026). Their integration into the simulation
comes later, probably as a simplified el / az table of the useful RCS values.

**Version 1.0.0** (5 Dec 2026, user): the version of the first truth calculations of the global radar model. The
compute code is that of 0.8.0 (unchanged since 4 Dec 2026 00:07); the FR and FR_B results, computed with 0.8.0, were
carried over to 1.0.0 without recomputing (`tools/restamp.py`, key `restamp` in their files). The other models
(F-117A, US, US_B, validation cylinders) still carry 0.7.0 results: stale, to be recomputed with 1.0.0.

Name of the method: **PO-SBR-FW** (Physical Optics + Shooting and Bouncing Rays + Fringe Wave; user, 5 Dec 2026):
physical optics at the first bounce (S1), shooting and bouncing rays with physical optics at every hit up to 3
bounces (S2), fringe-wave edge correction (Keller minus PO) and double diffraction (S3), surface materials weighting
each term.

Reference of the calculation model (equations, design choices, validation, limits):
`Documentation/design/ser_model.tex` and its PDF (pdflatex, three passes).

## Narrow peaks: directions added from the geometry (3 Dec 2026, version 0.8.0)

At the model's **Angular step** (1 deg by default) the narrow peaks -- facet speculars (width ~ lambda / L) and the
great circles normal to the long straight edges -- fell between the grid points (F-117A: leading edges and Ku bottom
specular 12-17 dB above the 1 deg grid). S1-S3 now add, band by band, directions predicted from the geometry
(`ser/peaks.py`, section `[peaks]` of `ser_params.toml`): a fine zone over the main lobe of every flat region whose
peak reaches 10 dBsm with its material (lobe narrower than 4 grid steps), and one row on the circle of every straight
edge reaching 0 dBsm. Stored per band as `S_peak_<band>` (`peak_az_deg_<band>`, `peak_el_deg_<band>`); the 3D view
uses them with the other fine samples, the maps and polar cuts stay on the grid. `python tools/count_peaks.py` counts
them without computing. Cost (computed directions): satellites +0 to +0.2 %, F-117A +4 % (S) to +25 % (Ku).
Diagnostic scripts (fine sweep, ray paths, fine-zone count): `diagnostics/README.md`.

## Use

- Window: `RCS Calculator.exe` at the root of the repository (models, computation, results, engine checks); it starts
  `RCS Calculator.bat` of this folder. Every file of the tool is in this folder: launcher (`tools/gen_launcher.py`,
  `tools/launcher.cs`), icon (`tools/gen_icon.py` -> `assets/icons/`), working notes (`Documentation/Working_notes/`).
- Command line, from this folder: `python run_all.py [model ...] [--plan] [--force] [--images] [--until S0|S1|S2|S3]
  [--only S0,S1,S2,S3] [--bands S|Ku|S,Ku] [--with-s1]` recomputes only the stale stages and redraws the images, model by model (a finished
  model can be studied while the next ones are computed). S1 is skipped (2 Dec 2026): S2 computes the first bounce
  again and keeps it apart (`Sb_<band>[:, :, 0]`), S3 is built on S2 only; `--with-s1` (or `python s1_po.py <model>`)
  runs it for diagnosis. `--only S2,S3` recomputes only the stages named (forced), without the earlier ones, which are
  used as stored even when out of date; in the window: **Recompute selected models** recomputes the stages ticked in the list
  next to it (S0, S1, S2, S3; only an unbroken run can be ticked, e.g. S2 + S3, not S1 + S3) for the selected models and
  the ticked bands (a confirmation lists the earlier stages out of date). Each stage cell of the
  models table gives its state per band, the time of its last computation and the date of its result file.
- Adding a model: put `models/<NAME>.obj` (ship frame: nose +Z, metres) and add `<NAME>` to `models.names` of
  `ser_params.toml` (or "Add model..." in the window). An OBJ in other axes, or with openings, goes through
  `python prepare_model.py SOURCE.obj NAME --nose=<axis> --el90=<axis>` first (proper rotation onto the ship frame,
  flat caps on every opening); the app's ship: `python prepare_model.py ../app/assets/models/LP_NISO.obj LP_NISO
  --nose=-Z --el90=-Y`.
- Every value lives in `ser_params.toml` (value, unit, status V / D / ?, source, date).
- Errors of the window (it runs without a console) are written to `out/_common/gui_errors.log` and shown, instead of closing it.

## The window

- **Models**: the table shows, per stage, the bands it is up to date for (`✔ S+C+X+Ku`, `✔ S`, `✔ S+C  ⟳ X+Ku`, `⟳`
  out of date, `✖` not computed); it follows the result files live during a run. Beside it, an interactive 3D preview
  of the selected model (coloured by material when it has some; perspective by default; the button in its top right
  corner names the current projection, click to switch to parallel and back). Column **Angular step (°)** (group Computation
  parameters, double-click to type): the step of that model's az / el grid, 0.1 to 10°, rounded to a divisor of 30°
  (`models.grid_deg`; others `angles.grid_deg`); a confirmation gives the expected time (~ 1 / step²), memory and
  disk; at 0.25° and below no fine nose cone / side band; the RCS bubble is drawn on a grid of about 1°, the maps and
  polar cuts at the full step. Column **Render half (mirror X)**: the left / right mirror
  (x -> -x, plane of the nose and +Y) imposed even when the mesh check did not find it exact: half the directions
  computed (the +X side), the other side by mirror, approximate for a model not exactly symmetric; the preview shows the
  mirror plane and the unused half in red (`models.force_mirror_x`). **Materials editor**: the materials editor (below).
- **Computation**: compute what is out of date / recompute the selected models / redraw the images; **Bands**
  any combination ticked in the drop-down list (the other bands already computed are kept, each with its own stamp,
  on the same grid).
- **Results**: maps, polar cuts, RCS bubbles per stage and band; **Interactive 3D view** opens `s1_view.py`.
- **Engine checks**: S1, S2, S3 and **Materials** (`materials_checks.py`).

## Interactive 3D view (`s1_view.py`)

Bubble of the RCS around the model (grey, in front of the bubble), colour scale -30 .. +35 dBsm by 10 dB, one font
for every product (`view.font`). Top centre: model, stage, band, frequencies computed, field shown. Bottom centre: the
RCS seen from the current aspect (the RCS the ship would see from the viewer's place). Mouse: rotation about the
model's centre (rotate left by displacement, `view.rotate_deg_per_side`; roll Ctrl + left; pan middle; zoom wheel). Keys: **F** band mean / band center (the
bubble, the dots and the aspect value; maps and polar cuts stay at the band center), **C** reference dots track
(mean in a 3 deg cone, `view.ref_cone_deg`) / detection (exact aspect), **P** perspective / parallel (opens in
perspective, `view.window_projection`), **X** export the view as a PNG.

## Steps

| Step (id) | Script | What |
|---|---|---|
| Mesh check (S0) | `s0_mesh_check.py` | OBJ check and repair (weld, clean, back-to-back pairs merged, outward orientation), curved surfaces refined (32-sided cylinders -> 128; not for the models of `models.refine_off`, Faceted object (no auto-smoothing) box of the table, ticked: faceted shapes such as the F-117A, whose shallow folds are true edges; the report gives the area the refinement moved), symmetries by distance to the surface, source polygon of every triangle kept (materials); `models/<NAME>_S0_repaired.obj` |
| Single bounce (PO) (S1) | `s1_po.py` | physical optics, first bounce, exact shadowing (ray tubes, GPU); diagnosis only, not run by `run_all.py` unless `--with-s1` (S2 contains the first bounce) |
| Multiple bounces (SBR) (S2) | `s2_sbr.py` | shooting and bouncing rays, up to 3 bounces, full polarisation, HV = VH enforced |
| Bounces + edges (S3) | `s3_edges.py` | edge diffraction (Keller minus PO) and edge-to-edge double diffraction; **the truth tables** `out/<NAME>/S3/<NAME>_S3.npz` |
| -- | `s1_view.py`, `s1_cuts.py`, `s1_maps.py` | RCS bubbles (3D), polar cuts, az / el maps |
| -- | `tools/bench_sbr.py` | speed bench of the S2 GPU engine on a fixed sample of directions, several models and both bands (time per direction, per-frequency and bounce shares, rays missed; `--compare TAG`: gap with an earlier kernel) |
| -- | `tools/restamp.py` | carries the results of models over to a new tool version without recomputing, when the compute code did not change (`python tools/restamp.py OLD_VERSION MODEL ...`; refuses a file whose stamp differs other than by the version) |
| -- | `render_all.py` | every image of one model (maps, cuts, bubbles of the stages given) in one process, without any window (bubbles rendered off screen): one step of `run_all.py` |
| -- | `s1_checks.py`, `s2_checks.py`, `s3_checks.py`, `materials_checks.py` | engine checks: closed forms (plate, sphere, cylinder, dihedral, trihedral), method of moments (Bempp-cl), materials (plates against the closed form of the layered surface, material and ray-tree kernels against the perfect-conductor kernel, sheet over metal, energy) |
| -- | `validation_cylinder.py` | the cylinder of the MathWorks `rcscylinder` example in its figure layout, against a PO closed form (`--icons`: a copy with the cylinder at its orientation under each tick) |

The window and the progress lines show the step names (`ser/stages.py`); the short ids S0..S3 remain the keys of the
output folders, file names and the `--stage` / `--until` options.

Outputs (`ser/outpaths.py`): `out/<model>/<stage>/` holds the files of one model and one stage (S0: report and
repaired mesh `<model>_mesh.npz`; S1-S3: `<model>_<stage>.npz` / `.md`, maps, polar cuts, RCS bubbles);
`out/_common/<stage>/` the files common to the models (S0 summary, engine checks, progress files, method-of-moments
caches); `out/_common/` the run_all log, `stage_times.json`, `validation/` and the GUI error log.

Directions: regular az / el grid every 1 deg, a fine cone of 10 deg around the nose every 0.25 deg and a fine band
of +-3 deg around the directions normal to the nose every 0.25 deg (`angles.side_fine_*`: the narrow broadside lobe
is resolved everywhere, not only near the grid poles). In the fine zones the bubble shows Gaussian means of the fine
samples over the area of a 1 deg cell.

Frame (since 1 December 2026): the OBJ axes are the ship frame of the radar app (`app/radar_system.toml`: +Z =
axis and nose, faces at phi = 0 / 90 / 180 / 270 deg from +X toward +Y). Aspect frame (x_s, y_s, z_s) = (+Z, +X, +Y)
of the OBJ: the nose at az 0 / el 0 as in the radar aspect tables, az +90 = +X (face 0), el +90 = +Y (face 90),
az 270 = -X (face 180), el -90 = -Y (face 270); H = e_az, V = e_el; S[..., i, j] with i = receive, j = transmit,
sigma = 4 pi |S|^2. The satellite OBJs were turned on that date (x, y, z) -> (z, x, y): same aspects as before.

## Materials

Library `[materials.*]` of `ser_params.toml` (values probable, status D unless validated: `generic_metal`, `cfrp`,
`gfrp`, `ram_generic`, `gold_canopy`, `ir_mirror`, `carbon_carbon`, `c_sic` validated by 3 Dec 2026; merged with the user's list
Materiaux_SER.xlsx on 2 Dec 2026): 31 materials in 8 categories (`category`): Metals (`generic_metal`, perfect conductor,
stands for every metal and alloy: |Gamma| >= 0.998), Composites and structure (`cfrp` 3e4 S/m, `gfrp` 2 mm sheet, `kevlar_epoxy`,
`carbon_carbon`, `c_sic`), Radomes and windows (`radome_quartz`, `scfs`, `pyroceram`, `si3n4`, `alumina`,
`polycarbonate`, `glass_windshield`, `plexiglas`), IR domes (`alon`, `sapphire`, `spinel`, `zns`, `znse`), Canopy films
and sheets (`gold_canopy`, `ir_mirror`), Absorbers and coatings (`ram_generic`, `ram_thin_ku`, `ram_thick_s`,
`pu_erosion`), Thermal protection and ablatives (`silica_phenolic`, `carbon_phenolic`, `cork_p50`), Satellite thermal
and power (`osr`, `solar_cell`, `betacloth`). Faces not assigned take `material_assign.default_material` (generic_metal).

- **Materials tree** of the editor: folded by category (open: those the model uses), one line per material with a short
  description (`label`), its model, the reflected / transmitted power at normal incidence at each band centre (dB) and its parameters.
  **Thickness of the selection...**: the selected faces of a slab or coated-metal material take a thickness of their
  own (`"thickness_mm"` of the assignment file; key `<material>@<t>mm` in the computation); **Standard thickness for the
  selection** removes it; assigning a material puts the faces back to its standard thickness.
- **Editor** (`ser_materials_editor.py`, button Materials editor): the source OBJ coloured by material. Click: one macro
  face (neighbouring polygons whose normals stay within the angle criterion, 30 deg by default: a faceted cylinder is
  3 faces); Shift or Ctrl + click: add / remove a face; a click beside the model clears the selection; Ctrl + drag (either direction): the faces visible in the
  rectangle lying for more than 50 % of their area in it (`material_assign.box_face_share`); Ctrl + Shift + drag removes. Assign, Save (or Ctrl + S): `models/<NAME>.materials.json`, one material per polygon of the
  OBJ (made for one version of the OBJ: flagged if the OBJ changes). **Check symmetry**: the symmetries the computation would use (found
  by S0, or the forced mirror) tested against the current assignment; the polygons on both sides of every material
  break are selected, to be given the same material (more than 0.1 % of the area: the symmetry is not used).
- **Physics**: reflection coefficients gamma_TE / gamma_TM (and t_TE / t_TM of the sheets) of each material by angle
  and frequency (transmission-line model of the layers), tables by 0.5 deg. At every hit the ray field is reflected
  with the hit triangle's coefficients and radiates by the PO currents of the total field (S1, S2). Slabs and sheets
  split the ray into a reflected and a transmitted branch (branches under 0.03 dropped, a transmission counts as a
  bounce, at most 2 transparent surfaces crossed on the way back). Edges (S3): the perfect-conductor fringe terms
  weighted by the materials of the two faces (first-order approximation). A symmetry the assignment breaks (more than
  0.1 % of the area changing material) is not used. All-metal models keep the perfect-conductor kernels unchanged.

## Planned work

- Narrow peaks of multiple bounces: closed with a caveat (3 Dec 2026), to be taken up again at the end of the
  development: angular step 0.25 deg by default (`angles.grid_deg`; the F-117A and the test cylinders keep 1 deg in
  `models.grid_deg`); checked on FR Ku only (`diagnostics/peak_check.py`: sampling loss at the 20 strongest peaks
  median 0.13 dB, max 0.44 dB); not checked: the other satellites, and the weaker multiple-bounce peaks apart from
  the strongest ones (single and multiple bounces are not stored apart).
- **Known limit, quiet sectors** (closed 3 Dec 2026): away from the peaks the engine is too low where guided waves and
  corners rule: 6-20 dB in the plane of thin plates near their tips, 8-20 dB when the radar looks at a plate corner
  obliquely (square plate, diagonal cut). The method of moments shows waves launched at the far corner of each edge
  and running back to the radar; no closed form with one coefficient fits several shapes (per-edge traveling waves,
  far-end launch, Michaeli equivalent currents and Sikta corners all tried, detail in the working notes). Small on
  irregular objects whose background is set by many scatterers; large on shapes built to be quiet.
  Weight on FR (point 10 of the review, closed by the user 4 Dec 2026): upper bound with every straight edge of at
  least 2 lambda adding |w|^2 L^2 / pi - 10 dB in a 20 deg cone about its axis (incoherent, no shadowing;
  `diagnostics/fr_edge_limits.py`, `Documentation/Working_notes/FR_edge_limits.md`): FR's longest straight edge is
  0.20 m, none in S; band-mean HH / VV change <= 0.2 dB, 0.00 % of the sphere > 1 dB (C-Ku); at the band centre
  <= 0.15 % > 1 dB (HH / VV), HV 1.6 % (Ku); band-mean HV 0.03 %.
- **Known limit, edge-lobe flanks and nulls** (point 11 of the review, closed by the user 4 Dec 2026): on the plates
  the edge lobes pass in their core (<= 2 dB) and flanks (<= 4 dB within 10 dB of the peak; 67.5 deg diamond,
  60 deg triangle), but the nulls are placed off and 7-21 dB wrong; the 45 deg diamond misses its cores by 2.5-3.4 dB
  (no clean edge lobe in the method of moments). On FR (`diagnostics/fr_edge_limits.py`) the edges are within 10 dB
  of the bounces on 13-48 % of the sphere (HH / VV) and dominate the band mean on <= 1.2 %; no deep minimum (10 dB
  under its 3 x 3 neighbours) survives the band averaging in HH / VV, 0.3-0.6 % of the sphere in HV: a misplaced
  edge null does not show in the co-polar tables.
- **Known limit, zero-thickness sheets near grazing** (closed 3 Dec 2026, option B; option A possible later):
  p polarisation (E in the plane of incidence), the engine is 6-18 dB too high within ~15 deg of the sheet plane
  (square plate of item 1: 80 / 85 deg 6.5 / 18.4 dB in S) and gives -15 to -47 dBsm of spurious VV in the plane of
  non-rectangular sheets (the method of moments gives exactly 0 edge-on; rectangular sheets are exact edge-on by the
  cancellation of their parallel edges). Option A, kept in `diagnostics/two_face.py` / `two_face_checks.py`: two-face
  model applied where x = sqrt(2 k D) sin(psi / 2) <= 0.5 (85 deg within 1-1.5 dB of the MoM, edge-on and in-plane
  VV exactly 0, no regression elsewhere; wider thresholds degrade the diagonal cut in VV); its reach on a 2 m panel
  is only +-1.6 deg (Ku) / +-3.6 deg (S) around the panel plane; porting needs the sheet polygons and a per-facet
  border distance in the PO kernel, then the reruns.
  Weight on FR (point 7 of the review, closed by the user 4 Dec 2026): if the grazing fringe of the open edges were
  10 dB too high, the total would change by more than 1 dB on at most 3.0 % of the sphere (HV, S band; HH / VV <= 1 %,
  X / Ku <= 0.6 %), 95 % percentile 0.08-0.72 dB (`diagnostics/sheet_weight.py`, `Documentation/Working_notes/FR_sheet_weight.md`).
- **Known limit, symmetries approximate on the edges** (closed by the user 4 Dec 2026, documented, nothing to develop):
  the stages compute the representative directions only and fill the others by the symmetries S0 accepted on the
  surface distance (`mesh.symmetry_*`), not on identical vertices. The sharp edges and their pieces depend on the exact
  mesh, so on a model that is only nearly symmetric the edge fringe of a mirrored direction is not the one computed
  there. FR (1 deg grid, band centre, `diagnostics/edge_hv_classes.py --sym`, `Documentation/Working_notes/FR_edge_hv_classes.md`):
  the stored edges are reproduced to 2e-8 by the same path; against the edges computed in every direction, the edge
  term alone is off by > 1 dB on ~30 % of the sphere, the S3 total keeps every median (0.02-0.09 dB) and is off by
  > 1 dB on the upper half of the sphere (S3 >= its median) on HH / VV 1.9 / 1.2 % (S), <= 1.2 % (C-Ku), HV 12.2 % (S),
  9.5 % (C), 5.2 % (X), 6.3 % (Ku); HV > 3 dB on 7.3 / 6.1 / 3.8 / 4.2 % of the whole sphere. The HV of S3 is already
  the least certain output (point 8 of the review). Remedy if needed: edges without symmetries on nearly symmetric
  models (~x4 on the S3 edges, ~+50 min per FR run in 4 bands, estimate).
- **Known limit, cross polarisation of the edges** (point 8 of the review, closed by the user 4 Dec 2026, kept as
  computed, nothing coded): the HV of S3 is the least certain output. On FR it comes from the first-order fringe of
  the opaque sheet edges (ram_generic in S / C, carbon_carbon in X / Ku; `diagnostics/edge_hv_classes.py`) and raises
  the S3 HV median by +4.1 dB in S, +0.9-1.3 dB in C-Ku. Against the method of moments off the symmetry planes (PEC
  square and diamond plates, S, conical cuts 30 / 60 / 80 deg from the normal; `diagnostics/edge_hv_mom.py`,
  `Documentation/Working_notes/edge_hv_mom.md`) the model's edge HV is 5-15 dB LOW (more toward grazing): likely
  underestimated off the edge normals, not overestimated. A correction would need the corner / guided waves of the
  quiet-sector limit above.
- **Ways to tighten the error margins** (listed 4 Dec 2026 after the fidelity review). **ABANDONED by the user on
  5 Dec 2026: an error of ~2 dB is acceptable** (about +-11 % on the detection range, R ~ sigma^(1/4)); point 4 of
  the review closed on that ground. B was stopped after its mesh steps (`diagnostics/mom_mesh_check.py`,
  `diagnostics/mom_wrap.py`: alpha wrap of FR OK, remesh not finished); the list is kept for reference. The
  planning margin for this error is a radar-side topic (app roadmap, phase 6). Present fidelity
  (synthesis, not a measurement of the whole object): FR co-polar band-mean levels ~1-2 dB (S ~2-3 dB, resonant
  parts), 3-4 dB direction by direction; HV indicative only (>= 5 dB, edge HV likely underestimated).
  - **B. Method of moments of the whole FR at 2 GHz** (point 4 of the review): measures the real error of the whole
    object instead of mechanism by mechanism. ~20 600 unknowns at lambda / 8, 6.8 GB dense (3 GHz ~46 000, 34 GB;
    4 GHz out of reach without a fast solver). Blocked by the mesh: a closed, MoM-usable remesh of the 67 parts
    (pymeshlab; `diagnostics/part_mom.py` does it for one part with gmsh). Stopped 5 Dec 2026 (see above).
  - **A. Hybrid method**: method of moments on the small resonant parts (66 of FR's 67 parts below ka 10 at 2 GHz),
    asymptotic engine on the body; the main lever on the S-band gap (~2 dB, nozzle part). Costly: coupling between
    parts, MoM per part and per frequency.
  - **C. Impedance-wedge (Maliuzhinets) diffraction for the non-metal edges**: the HV of FR comes from the ram_generic
    edges, weighted today by w at normal incidence; gain uncertain, possibly several dB on HV.
  - **D. Uniform (UTD) coefficients on thin sheets**: sheets near grazing; small on FR (point 7: <= 3 % of the
    sphere > 1 dB). Option A of the sheets (`diagnostics/two_face.py`) is the cheaper partial version.
  - **E. Creeping waves**: shadow side of rounded bodies, mostly S band; small in Ku.
  - **F. Edges without the symmetries**: known remedy of the 'symmetries approximate on the edges' limit (HV, 5-12 %
    of the upper half of the sphere), ~+50 min per FR run in 4 bands.
  - **G. EMCC benchmarks (ogive, NASA almond)**: validation of smooth bodies against published measurements; adds
    confidence, tightens nothing.
  - **H. Fast method of moments (MLFMM) above 2 GHz**: exact references in C / X; a new tool, for references only.
  Already tried and dropped or adopted: see the known limits above and the working notes (per-edge traveling waves,
  far-end launch, Michaeli equivalent currents, Sikta corners, per-face edge kernel dropped; rho^p edge weights, fine
  peak zones, 0.25 deg step, ray / bounce convergence adopted). Not reducible by computation: the material values
  (plausible, not measured) and the geometry of the fictional models, whose uncertainty likely outweighs the method's;
  how far to tighten depends on the accuracy the radar needs (target fluctuation likely beyond +-2 dB), to be set.
- Integration of the Bounces + edges tables (`out/<model>/S3`) as the truth of the simulation, decisions of 6 Dec 2026
  (user; `../app/Documentation/project/Decision_journal.md`, phase 6): an export of a compact truth table per model (the radar's
  S and Ku bands, 0.5 deg el / az grid, VV and HV for the linear e_v transmitted and dual-polarised reception, the
  stamps), read by the simulation at the transmitted frequency; one file per object, FR by default for the RV class,
  FR_B as a custom file; the roll of the target comes from its full attitude in the scenario; the class RCS offset is
  not applied to an object with a file. The F-117A model is a personal test, never a truth model. **Done 6 Dec 2026**:
  `python tools/export_truth.py <MODEL>` writes `../app/assets/rcs/<MODEL>_truth.npz` and its report (0.5 deg cells:
  mean power and spread in dB of the 0.25 deg points; PV, PH and the cross term C for any transmitted polarisation;
  the 4 frequencies bracketing each radar band), read by `../app/sim/rcs_truth.py`; FR exported, FR_B once
  recomputed.
- Materials: values to be validated one by one (status D);
  exact impedance-wedge diffraction for the edges of non-metal faces; multiple reflections between a sheet and what
  lies behind it beyond the bounce limit.

## Model credits

- `models/F-117A.obj`: cleaned on 2 Dec 2026 (bombs and arrestor hook removed, every polygon made planar,
  see the header of the file and the working notes); the source file is kept as `models/F-117A_original.obj`.
