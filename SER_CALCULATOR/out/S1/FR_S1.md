# S1 -- FR: physical optics, first bounce, exact shadowing

SER_CALCULATOR 0.7.0; 2026-11-30 23:56; mesh `out/S0/FR_mesh.npz` (249734 triangles); frame (x_s, y_s, z_s) = (+Y, +Z, +X) of the OBJ; symmetries used: mirror x -> -x (YZ plane), mirror z -> -z (XY plane), mirror x <-> z (diagonal plane), rotation 180 deg about Y, rotation 90 deg about Y.

Directions: grid 181 el × 360 az + 5025 in the fine cone = 70185, of which 17244 distinct computed; GPU cuda:0 (NVIDIA Warp), 256 directions per launch; total 0.2 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean / max) | Hits per direction (mean) | Wall time (min) |
|---|---|---|---|---|---|
| S | 2.600–2.930 (11) | 5.12 | 2.56e+04 / 4.95e+04 | 1.34e+04 | 0.0 |
| Ku | 13.500–14.500 (11) | 2.07 | 1.56e+05 / 3.02e+05 | 8.21e+04 | 0.1 |

## RCS at the band centre (HH = VV at the first bounce, dBsm)

| Band | f (GHz) | Nose (az 0, el 0) | Max (az, el) | Median (solid angle) | Min |
|---|---|---|---|---|---|
| S | 2.765 | -0.3 | 8.2 (84°, -76°) | -9.1 | -50.7 |
| Ku | 14.000 | 12.8 | 15.7 (180°, 0°) | -9.0 | -47.7 |

Maps: `FR_S1_S_HH.png`, `FR_S1_S_VV.png`, `FR_S1_Ku_HH.png`, `FR_S1_Ku_VV.png`.
