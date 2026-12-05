# S1 -- FR_B: physical optics, first bounce, exact shadowing

SER_CALCULATOR 0.8.0; 2026-12-05 00:48; mesh `out/FR_B/S0/FR_B_mesh.npz` (414988 triangles); frame (x_s, y_s, z_s) = (+Z, +X, +Y) of the OBJ (ship frame); symmetries used: mirror el -> -el (plane nose / az 90), mirror az -> -az (plane nose / el 90), mirror az 90 <-> el 90 (diagonal plane), rotation 180 deg about the nose, rotation 90 deg about the nose; materials (models/<model>.materials.json): c_sic 0.1419 m², carbon_carbon 0.4372 m², cfrp 0.1263 m², generic_metal 0.08055 m², gfrp 0.4631 m², gold_canopy 0.0009402 m², ir_mirror 0.04579 m², ram_generic 2.388 m²; bands computed in this run: S, C, X, Ku.

Directions: grid 721 el × 1440 az + 0 in the fine nose cone + 0 in the fine side band = 1038240, of which 258661 distinct computed; narrow-peak directions (ser/peaks.py): 0 edge circles (0 directions), per band S 0 (0 facet zones), C 0 (0 facet zones), X 0 (0 facet zones), Ku 0 (0 facet zones); GPU cuda:0 (NVIDIA Warp), materials, 256 directions per launch; total 16.6 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean / max) | Hits per direction (mean) | Wall time (min) |
|---|---|---|---|---|---|
| S | 2.091–3.909 (11) | 3.75 | 1.02e+05 / 2.33e+05 | 4.71e+04 | 1.9 |
| C | 4.182–7.818 (11) | 3.75 | 1.02e+05 / 2.33e+05 | 4.71e+04 | 1.9 |
| X | 8.182–11.818 (11) | 2.50 | 2.28e+05 / 5.23e+05 | 1.06e+05 | 3.5 |
| Ku | 12.273–17.727 (11) | 1.67 | 5.13e+05 / 1.18e+06 | 2.39e+05 | 6.6 |

## RCS at the band center (HH = VV at the first bounce, dBsm)

| Band | f (GHz) | Nose (az 0, el 0) | Max (az, el) | Median (solid angle) | Min |
|---|---|---|---|---|---|
| S | 3.000 | -4.7 | 5.6 (179°, -90°) | -12.7 | -68.3 |
| C | 6.000 | -4.4 | 6.4 (90°, 0°) | -12.4 | -75.9 |
| X | 10.000 | -8.2 | 8.5 (143°, -89°) | -12.8 | -63.1 |
| Ku | 15.000 | 6.1 | 11.0 (108°, -88°) | -12.2 | -67.8 |

Maps: `FR_B_S1_S_HH.png`, `FR_B_S1_S_VV.png`, `FR_B_S1_C_HH.png`, `FR_B_S1_C_VV.png`, `FR_B_S1_X_HH.png`, `FR_B_S1_X_VV.png`, `FR_B_S1_Ku_HH.png`, `FR_B_S1_Ku_VV.png`.
