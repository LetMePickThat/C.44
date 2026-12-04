# Diagnostics (3 Dec 2026)

One-off scripts of the review of `Revue_SER_F-117A_S3.md` and of the narrow-peak priority issue (README, Priority
issue; working notes, PRIORITY ISSUE). They use the engines of the tool and write nothing in `out/` (but `peak_check.py`, which writes its report beside
the model's S3 result); the outputs go to the folder given or to the screen. MoM caches are read from
`out/_common/S3/mom_cache_*.npz` (`mec_plate_diag.py` writes its own there). GPU scripts: run them only when no
computation is running.

| Script | What | Use |
|---|---|---|
| `fine_sweep.py` | GPU: S2 + S3 engines (materials, edges, double diffraction) on fine windows of a model (S 0.05 deg, Ku 0.01 deg; edge normals az 67.5 / 112.5 / 247.5 / 292.5 at el 0, top / bottom speculars), fine maximum against the whole-degree points; 310 s on the F-117A | `python fine_sweep.py MODEL OUTDIR` |
| `trace_paths.py` | CPU (Open3D): the ray paths (OBJ groups, materials, bounce order) returning toward the radar in one direction | `python trace_paths.py MODEL AZ EL [spacing_mm] [cone_deg]` |
| `fine_zone_count.py` | CPU: fine-zone directions per model and band for draft rules (facet peaks, edge circles; upper bounds, parallel facets / edges not merged) | `python fine_zone_count.py` |
| `check_edge2_fast.py` | GPU: double diffraction, former kernel against the fast one (gap, speed) | `python check_edge2_fast.py OUTDIR [NDIR]` |
| `cmp_old_new.py` | results of a model against the S / Ku backup made before the 2-18 GHz switch | `python cmp_old_new.py MODEL S,Ku [BACKUP_OUT_DIR]` |
| `peak_check.py` | GPU: work 1 check of the angular step: the N strongest local maxima of a stored S3 result, fine 2D windows (0.025 deg, +-1.5 grid steps), same engines; sampling loss and reproduction of the stage; FR Ku: 20 peaks, 148 s, loss max 0.44 dB | `python peak_check.py MODEL BAND [N]` |
| `s2_controls.py` | GPU: S2 settings on a model, same engine, fixed directions (Fibonacci + the strongest S3 peaks): rays x2, 4 / 5 bounces, 4 crossings, deep (5 bounces, 4 crossings, branch 0.01) against the base; writes only to OUTDIR; FR S + Ku (3 Dec 2026): 3030 directions per band, ~25 min with a stage running (report `Documentation/Working_notes/FR_s2_controls.md`) | `python s2_controls.py peaks MODEL OUTDIR [N]`, then `run MODEL OUTDIR BANDS [N_DIRS] [VARIANTS]` |
| `tw_second_shapes.py` | numpy: traveling waves per edge (near-end Peters form) on the 67.5 / 45 deg diamonds and the 60 deg triangle against the MoM tables (checks.md, checks_tw.md) | `python tw_second_shapes.py` |
| `tw_far_launch.py` | numpy: far-end launch traveling-wave form, one C fitted then frozen, and the best C per case | `python tw_far_launch.py` |
| `edge_current.py` | MoM (bempp): current along each edge of the plates cut in their plane, fitted as driven + two free waves | `python edge_current.py` |
| `fringe_zones.py` | MoM (bempp): MoM minus PO field radiated zone by zone (corners, edges, interior) | `python fringe_zones.py` |
| `mec_proto.py` | numpy: Michaeli fringe equivalent edge currents and a numpy copy of the S3 edge kernel; check on the Keller cone | `python mec_proto.py` |
| `mec_shapes.py` | numpy: MEC vs Keller vs MoM on the in-plane cuts | `python mec_shapes.py` |
| `mec_plate_diag.py` | MoM (bempp, cached) + engines: square plate diagonal cut, engine and MEC against the MoM | `python mec_plate_diag.py BAND` |
| `sheet_grazing.py` | GPU + numpy: square plate principal cut near grazing (HH = p): far-edge transition variants against the MoM | `python sheet_grazing.py` |
| `two_face.py` | functions: two-face model of a zero-thickness sheet near grazing (PO p current x (2T - 1), far edges p-p x (2T - 1)^2) | imported |
| `two_face_checks.py` | GPU + numpy: two-face model against the cached MoM (principal and diagonal cuts, in-plane VV of the three shapes), applied everywhere or only where x <= x0 (option A) | `python two_face_checks.py` |
| `sheet_edge_mom.py` | MoM (bempp, resistive sheet: EFIE + R_s Gram) + engines: square plates of resistive / thin dielectric sheets, principal cut, edge weight variants (rho, rho^2) against the MoM (point 2, 3 Dec 2026) | `python sheet_edge_mom.py OUTDIR CACHE_DIR BANDS CASES` |
| `part_mom.py` | gmsh remesh + MoM of one connected part of a model against S2 + S3 (PEC), cut about its axis (FR nozzle, points 4 and 9), HH / VV and HV (point 8a) | `python part_mom.py NAME RANK OUTDIR BANDS [N_LAMBDA] [STEP_DEG]` |
| `edge_hv_mom.py` | MoM (bempp, PEC) + engines: square and diamond plates on conical cuts (polar angle from the normal fixed, azimuth 0-90 deg), off the symmetry planes, for the cross polarisation of the edge fringe (point 8c) | `python edge_hv_mom.py OUTDIR CACHE_DIR BANDS [THETAS] [PHI_STEP]` (MoM ~4 min per ring in S) |
| `sheet_weight.py` | CPU (Warp on the CPU): weight of the open edges near grazing on a stored S3 (point 7): at-risk fringe within 15 deg of their plane against the total, change of the total if it is 10 dB too high | `python sheet_weight.py MODEL OUTDIR [BANDS]` (`SHEET_STEP=40` for a 10 deg trial) |
| `post_run.py` | after a full run of a model: waits for its end, checks the edge weights of the S3 report (rho^p), S2 vs S3 by polarisation (point 8), sheet_weight (point 7), 1 deg extract of S2 / S3 for the other PC (`Documentation/Working_notes/data/`), then commits and pushes reports and analyses | `python post_run.py MODEL` |
| `edge_hv_classes.py` | GPU (or `--cpu`): first-order edge fringe recomputed class by class (groups of the S3 report) on the 1 deg extract, band centre (point 8b): consistency with the stored edges, per-class HH / VV / HV medians, share where a class dominates the edge HV, effect on S3 HV of removing each class; `--sym`: the classes on the representative directions expanded by the symmetries as S3 (check against the stored edges) and against the direct computation, with the effect on the S3 total | `python edge_hv_classes.py MODEL [BANDS] [--cpu] [--sym]` (default S) |
| `fr_edge_limits.py` | CPU, 1 deg extract + S0 mesh (points 10 / 11 of the review): upper bound of the guided waves (every straight edge >= 2 lambda adds |w|^2 L^2 / pi - 10 dB in a 20 deg cone about its axis, incoherent, no shadowing) as the change of the S3 total at the band centre and in the band mean; share of the sphere where the edges dominate / count (centre and band mean) and band-mean minima that survive the averaging there | `python fr_edge_limits.py MODEL [BANDS]` (default S,C,X,Ku) |
