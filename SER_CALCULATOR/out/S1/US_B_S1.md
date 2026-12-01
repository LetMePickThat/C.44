# S1 -- US_B: physical optics, first bounce, exact shadowing

SER_CALCULATOR 0.7.0; 2026-12-01 18:48; mesh `out/S0/US_B_mesh.npz` (531906 triangles); frame (x_s, y_s, z_s) = (+Z, +X, +Y) of the OBJ (ship frame); symmetries used: mirror el -> -el (plane nose / az 90).

Directions: grid 181 el × 360 az + 5025 in the fine cone = 70185, of which 34785 distinct computed; GPU cuda:0 (NVIDIA Warp), 256 directions per launch; total 0.5 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean / max) | Hits per direction (mean) | Wall time (min) |
|---|---|---|---|---|---|
| S | 2.600–2.930 (11) | 5.12 | 4.4e+04 / 9.7e+04 | 2.58e+04 | 0.1 |
| Ku | 13.500–14.500 (11) | 2.07 | 2.69e+05 / 5.93e+05 | 1.58e+05 | 0.3 |

## RCS at the band centre (HH = VV at the first bounce, dBsm)

| Band | f (GHz) | Nose (az 0, el 0) | Max (az, el) | Median (solid angle) | Min |
|---|---|---|---|---|---|
| S | 2.765 | -4.2 | 19.6 (90°, 0°) | -10.3 | -55.8 |
| Ku | 14.000 | 8.2 | 28.5 (97°, -89°) | -10.8 | -61.9 |

Maps: `US_B_S1_S_HH.png`, `US_B_S1_S_VV.png`, `US_B_S1_Ku_HH.png`, `US_B_S1_Ku_VV.png`.
