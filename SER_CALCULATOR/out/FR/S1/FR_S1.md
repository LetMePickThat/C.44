# S1 -- FR: physical optics, first bounce, exact shadowing

SER_CALCULATOR 0.8.0; 2026-12-04 00:23; mesh `out/FR/S0/FR_mesh.npz` (319594 triangles); frame (x_s, y_s, z_s) = (+Z, +X, +Y) of the OBJ (ship frame); symmetries used: mirror el -> -el (plane nose / az 90), mirror az -> -az (plane nose / el 90), mirror az 90 <-> el 90 (diagonal plane), rotation 180 deg about the nose, rotation 90 deg about the nose; materials (models/<model>.materials.json): c_sic 0.1419 m², carbon_carbon 0.2953 m², cfrp 0.0467 m², generic_metal 0.01062 m², gfrp 0.4199 m², gold_canopy 0.0009403 m², ir_mirror 0.04579 m², ram_generic 1.13 m²; bands computed in this run: S, C, X, Ku.

Directions: grid 721 el × 1440 az + 0 in the fine nose cone + 0 in the fine side band = 1038240, of which 258661 distinct computed; narrow-peak directions (ser/peaks.py): 0 edge circles (0 directions), per band S 0 (0 facet zones), C 0 (0 facet zones), X 0 (0 facet zones), Ku 0 (0 facet zones); GPU cuda:0 (NVIDIA Warp), materials, 256 directions per launch; total 11.5 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean / max) | Hits per direction (mean) | Wall time (min) |
|---|---|---|---|---|---|
| S | 2.091–3.909 (11) | 3.75 | 4.88e+04 / 9.24e+04 | 2.61e+04 | 1.2 |
| C | 4.182–7.818 (11) | 3.75 | 4.88e+04 / 9.24e+04 | 2.61e+04 | 1.2 |
| X | 8.182–11.818 (11) | 2.50 | 1.1e+05 / 2.07e+05 | 5.88e+04 | 2.2 |
| Ku | 12.273–17.727 (11) | 1.67 | 2.46e+05 / 4.66e+05 | 1.32e+05 | 4.1 |

## RCS at the band center (HH = VV at the first bounce, dBsm)

| Band | f (GHz) | Nose (az 0, el 0) | Max (az, el) | Median (solid angle) | Min |
|---|---|---|---|---|---|
| S | 3.000 | -4.7 | -0.4 (272°, -16°) | -13.0 | -67.7 |
| C | 6.000 | -4.4 | 2.2 (91°, 0°) | -12.7 | -64.5 |
| X | 10.000 | -8.2 | 6.4 (91°, 0°) | -13.0 | -63.3 |
| Ku | 15.000 | 6.1 | 8.6 (176°, -90°) | -12.6 | -60.0 |

Maps: `FR_S1_S_HH.png`, `FR_S1_S_VV.png`, `FR_S1_C_HH.png`, `FR_S1_C_VV.png`, `FR_S1_X_HH.png`, `FR_S1_X_VV.png`, `FR_S1_Ku_HH.png`, `FR_S1_Ku_VV.png`.
