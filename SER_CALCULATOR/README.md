# SER_CALCULATOR -- RCS of the satellite 3D models

Standalone tool computing the radar cross section (RCS) of the satellite models (`models/*.obj`) in the two radar
bands, read from `../app/radar_system.toml`. Its tables are the **truth** of the targets: the radar's target classes
(`[targets.*]`) stay the designer's approximate models (user, 1 December 2026). Their integration into the simulation
comes later, probably as a simplified el / az table of the useful RCS values.

## Use

- Window: `RCS Calculator.exe` at the root of the repository (models, computation, results, engine checks); it starts
  `RCS Calculator.bat` of this folder. Every file of the tool is in this folder: launcher (`tools/gen_launcher.py`,
  `tools/launcher.cs`), icon (`tools/gen_icon.py` -> `assets/icons/`), working notes (`Documentation/Working_notes/`).
- Command line, from this folder: `python run_all.py [model ...] [--plan] [--force] [--images] [--until S0|S1|S2|S3]`
  recomputes only the stale stages (stamps: sha256 of the OBJ and of the parameter values each stage depends on) and
  redraws the images.
- Adding a model: put `models/<NAME>.obj` (ship frame: nose +Z, metres) and add `<NAME>` to `models.names` of
  `ser_params.toml` (or "Add model..." in the window). An OBJ in other axes, or with openings, goes through
  `python prepare_model.py SOURCE.obj NAME --nose=<axis> --el90=<axis>` first (proper rotation onto the ship frame,
  flat caps on every opening); the app's ship: `python prepare_model.py ../app/assets/models/LP_NISO.obj LP_NISO
  --nose=-Z --el90=-Y`.
- Every value lives in `ser_params.toml` (value, unit, status V / D / ?, source, date).

## Steps

| Step (id) | Script | What |
|---|---|---|
| Mesh check (S0) | `s0_mesh_check.py` | OBJ check and repair (weld, clean, back-to-back pairs merged, outward orientation), curved surfaces refined (32-sided cylinders -> 128), symmetries by distance to the surface; `models/<NAME>_S0_repaired.obj` |
| Single bounce (PO) (S1) | `s1_po.py` | physical optics, first bounce, exact shadowing (ray tubes, GPU) |
| Multiple bounces (SBR) (S2) | `s2_sbr.py` | shooting and bouncing rays, up to 3 bounces, full polarisation, HV = VH enforced |
| Bounces + edges (S3) | `s3_edges.py` | edge diffraction (Keller minus PO) and edge-to-edge double diffraction; **the truth tables** `out/S3/<NAME>_S3.npz` |
| -- | `s1_view.py`, `s1_cuts.py`, `s1_maps.py` | RCS bubbles (3D), polar cuts, az / el maps |
| -- | `s1_checks.py`, `s2_checks.py`, `s3_checks.py` | engine checks: closed forms (plate, sphere, cylinder, dihedral, trihedral), method of moments (Bempp-cl) |

The window and the progress lines show the step names (`ser/stages.py`); the short ids S0..S3 remain the keys of the
output folders (`out/S1` ...), file names and the `--stage` / `--until` options.

Frame (since 1 December 2026): the OBJ axes are the ship frame of the radar app (`app/radar_system.toml`: +Z =
axis and nose, faces at phi = 0 / 90 / 180 / 270 deg from +X toward +Y). Aspect frame (x_s, y_s, z_s) = (+Z, +X, +Y)
of the OBJ: the nose at az 0 / el 0 as in the radar aspect tables, az +90 = +X (face 0), el +90 = +Y (face 90),
az 270 = -X (face 180), el -90 = -Y (face 270); H = e_az, V = e_el; S[..., i, j] with i = receive, j = transmit,
sigma = 4 pi |S|^2. The satellite OBJs were turned on that date (x, y, z) -> (z, x, y): same aspects as before.

## Planned work

- **1 December 2026, later in the day: layout of the images** -- size and placement of the legends, reference
  circles and their labels, titles, colour bar and captions on the RCS bubbles, polar cuts and az / el maps.
- Later: integration of the Bounces + edges tables (`out/S3`) as the truth of the simulation (simplified el / az table, radar polarisation
  of the app: linear e_v transmitted, dual-polarised reception, roll of the target averaged or drawn).
- Option noted (user, 30 November 2026): a material table per OBJ object (MLI, CFRP, dielectric windows, absorbers);
  today every surface is a perfect conductor and every panel perfectly flat (upper bound of the RCS).
