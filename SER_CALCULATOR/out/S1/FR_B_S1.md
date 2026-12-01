# S1 -- FR_B: physical optics, first bounce, exact shadowing

SER_CALCULATOR 0.7.0; 2026-12-01 22:29; mesh `out/S0/FR_B_mesh.npz` (318034 triangles); frame (x_s, y_s, z_s) = (+Z, +X, +Y) of the OBJ (ship frame); symmetries used: mirror el -> -el (plane nose / az 90), mirror az -> -az (plane nose / el 90), mirror az 90 <-> el 90 (diagonal plane), rotation 180 deg about the nose, rotation 90 deg about the nose.

Directions: grid 181 el × 360 az + 5025 in the fine nose cone + 36000 in the fine side band = 106185, of which 21717 distinct computed; GPU cuda:0 (NVIDIA Warp), 256 directions per launch; total 0.3 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean / max) | Hits per direction (mean) | Wall time (min) |
|---|---|---|---|---|---|
| S | 2.600–2.930 (11) | 5.12 | 5e+04 / 1.25e+05 | 2.5e+04 | 0.1 |
| Ku | 13.500–14.500 (11) | 2.07 | 3.05e+05 / 7.63e+05 | 1.53e+05 | 0.2 |

## RCS at the band center (HH = VV at the first bounce, dBsm)

| Band | f (GHz) | Nose (az 0, el 0) | Max (az, el) | Median (solid angle) | Min |
|---|---|---|---|---|---|
| S | 2.765 | -0.3 | 14.3 (89°, -74°) | -8.7 | -48.5 |
| Ku | 14.000 | 12.8 | 17.7 (89°, -54°) | -8.3 | -51.2 |

Maps: `FR_B_S1_S_HH.png`, `FR_B_S1_S_VV.png`, `FR_B_S1_Ku_HH.png`, `FR_B_S1_Ku_VV.png`.
