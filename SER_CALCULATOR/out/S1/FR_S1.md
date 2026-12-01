# S1 -- FR: physical optics, first bounce, exact shadowing

SER_CALCULATOR 0.7.0; 2026-12-02 00:35; mesh `out/S0/FR_mesh.npz` (249734 triangles); frame (x_s, y_s, z_s) = (+Z, +X, +Y) of the OBJ (ship frame); symmetries used: mirror el -> -el (plane nose / az 90), mirror az -> -az (plane nose / el 90), mirror az 90 <-> el 90 (diagonal plane), rotation 180 deg about the nose, rotation 90 deg about the nose; materials (models/<model>.materials.json): aluminium 2.044 m², ir_mirror 0.04579 m²; bands computed in this run: S, Ku.

Directions: grid 181 el × 360 az + 5025 in the fine nose cone + 36000 in the fine side band = 106185, of which 21717 distinct computed; GPU cuda:0 (NVIDIA Warp), materials, 256 directions per launch; total 0.5 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean / max) | Hits per direction (mean) | Wall time (min) |
|---|---|---|---|---|---|
| S | 2.600–2.930 (11) | 5.12 | 2.46e+04 / 4.95e+04 | 1.38e+04 | 0.1 |
| Ku | 13.500–14.500 (11) | 2.07 | 1.5e+05 / 3.02e+05 | 8.48e+04 | 0.3 |

## RCS at the band center (HH = VV at the first bounce, dBsm)

| Band | f (GHz) | Nose (az 0, el 0) | Max (az, el) | Median (solid angle) | Min |
|---|---|---|---|---|---|
| S | 2.765 | -0.3 | 8.2 (85°, -74°) | -9.1 | -44.9 |
| Ku | 14.000 | 12.8 | 15.7 (180°, 0°) | -9.0 | -56.5 |

Maps: `FR_S1_S_HH.png`, `FR_S1_S_VV.png`, `FR_S1_Ku_HH.png`, `FR_S1_Ku_VV.png`.
