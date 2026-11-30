# SER_CALCULATOR -- RCS of the satellite 3D models

Standalone tool computing the radar cross section (RCS) of the satellite models (`models/*.obj`) in the two radar
bands, read from `../app/radar_system.toml`. Its tables are the **truth** of the targets: the radar's target classes
(`[targets.*]`) stay the designer's approximate models (user, 1 December 2026). Their integration into the simulation
comes later, probably as a simplified el / az table of the useful RCS values.

## Use

- Window: `RCS Calculator.exe` at the root of the repository (models, computation, results, engine checks).
- Command line, from this folder: `python run_all.py [model ...] [--plan] [--force] [--images] [--until SX]`
  recomputes only the stale stages (stamps: sha256 of the OBJ and of the parameter values each stage depends on) and
  redraws the images.
- Adding a model: put `models/<NAME>.obj` (Y up, nose +Y, metres) and add `<NAME>` to `models.names` of
  `ser_params.toml` (or "Add model..." in the window).
- Every value lives in `ser_params.toml` (value, unit, status V / D / ?, source, date).

## Steps

| Step | Script | What |
|---|---|---|
| S0 | `s0_mesh_check.py` | OBJ check and repair (weld, clean, back-to-back pairs merged, outward orientation), curved surfaces refined (32-sided cylinders -> 128), symmetries by distance to the surface; `models/<NAME>_S0_repaired.obj` |
| S1 | `s1_po.py` | physical optics, first bounce, exact shadowing (ray tubes, GPU) |
| S2 | `s2_sbr.py` | shooting and bouncing rays, up to 3 bounces, full polarisation, HV = VH enforced |
| S3 | `s3_edges.py` | edge diffraction (Keller minus PO) and edge-to-edge double diffraction; **the truth tables** `out/S3/<NAME>_S3.npz` |
| -- | `s1_view.py`, `s1_cuts.py`, `s1_maps.py` | RCS bubbles (3D), polar cuts, az / el maps |
| -- | `s1_checks.py`, `s2_checks.py`, `s3_checks.py` | engine checks: closed forms (plate, sphere, cylinder, dihedral, trihedral), method of moments (Bempp-cl) |

Frame: (x_s, y_s, z_s) = (+Y, +Z, +X) of the OBJ, az from the nose toward +Z, el toward +X; H = e_az, V = e_el;
S[..., i, j] with i = receive, j = transmit, sigma = 4 pi |S|^2.

## Planned work

- **1 December 2026, later in the day: layout of the images** -- size and placement of the legends, reference
  circles and their labels, titles, colour bar and captions on the RCS bubbles, polar cuts and az / el maps.
- Later: integration of the S3 tables as the truth of the simulation (simplified el / az table, radar polarisation
  of the app: linear e_v transmitted, dual-polarised reception, roll of the target averaged or drawn).
- Option noted (user, 30 November 2026): a material table per OBJ object (MLI, CFRP, dielectric windows, absorbers);
  today every surface is a perfect conductor and every panel perfectly flat (upper bound of the RCS).
