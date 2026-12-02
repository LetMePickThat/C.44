# S1 -- US: physical optics, first bounce, exact shadowing

SER_CALCULATOR 0.7.0; 2026-12-01 22:32; mesh `out/S0/US_mesh.npz` (286614 triangles); frame (x_s, y_s, z_s) = (+Z, +X, +Y) of the OBJ (ship frame); symmetries used: mirror el -> -el (plane nose / az 90).

Directions: grid 181 el × 360 az + 5025 in the fine nose cone + 36000 in the fine side band = 106185, of which 52611 distinct computed; GPU cuda:0 (NVIDIA Warp), 256 directions per launch; total 0.6 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean / max) | Hits per direction (mean) | Wall time (min) |
|---|---|---|---|---|---|
| S | 2.600–2.930 (11) | 5.12 | 5.44e+04 / 8.78e+04 | 1.66e+04 | 0.1 |
| Ku | 13.500–14.500 (11) | 2.07 | 3.32e+05 / 5.36e+05 | 1.02e+05 | 0.4 |

## RCS at the band center (HH = VV at the first bounce, dBsm)

| Band | f (GHz) | Nose (az 0, el 0) | Max (az, el) | Median (solid angle) | Min |
|---|---|---|---|---|---|
| S | 2.765 | -9.1 | 10.9 (91°, -36°) | -8.2 | -48.4 |
| Ku | 14.000 | 8.8 | 19.3 (90°, 0°) | -9.2 | -54.9 |

Maps: `US_S1_S_HH.png`, `US_S1_S_VV.png`, `US_S1_Ku_HH.png`, `US_S1_Ku_VV.png`.
