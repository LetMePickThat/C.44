# Diagnostics (3 Dec 2026)

One-off scripts of the review of `Revue_SER_F-117A_S3.md` and of the narrow-peak priority issue (README, Priority
issue; working notes, PRIORITY ISSUE). They use the engines of the tool and write nothing in `out/`; the outputs go to
the folder given. GPU scripts: run them only when no computation is running.

| Script | What | Use |
|---|---|---|
| `fine_sweep.py` | GPU: S2 + S3 engines (materials, edges, double diffraction) on fine windows of a model (S 0.05 deg, Ku 0.01 deg; edge normals az 67.5 / 112.5 / 247.5 / 292.5 at el 0, top / bottom speculars), fine maximum against the whole-degree points; 310 s on the F-117A | `python fine_sweep.py MODEL OUTDIR` |
| `trace_paths.py` | CPU (Open3D): the ray paths (OBJ groups, materials, bounce order) returning toward the radar in one direction | `python trace_paths.py MODEL AZ EL [spacing_mm] [cone_deg]` |
| `fine_zone_count.py` | CPU: fine-zone directions per model and band for draft rules (facet peaks, edge circles; upper bounds, parallel facets / edges not merged) | `python fine_zone_count.py` |
| `check_edge2_fast.py` | GPU: double diffraction, former kernel against the fast one (gap, speed) | `python check_edge2_fast.py OUTDIR [NDIR]` |
| `cmp_old_new.py` | results of a model against the S / Ku backup made before the 2-18 GHz switch | `python cmp_old_new.py MODEL S,Ku [BACKUP_OUT_DIR]` |
