# S1 -- US: physical optics, first bounce, exact shadowing

SER_CALCULATOR 0.5.0; 2026-11-30 22:22; mesh `out/S0/US_mesh.npz` (167498 triangles); frame (x_s, y_s, z_s) = (+Y, +Z, +X) of the OBJ; symmetries used: mirror x -> -x (YZ plane).

Directions: grid 181 el × 360 az + 5025 in the fine cone = 70185, of which 34785 distinct computed; GPU cuda:0 (NVIDIA Warp), 256 directions per launch; total 0.2 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean / max) | Hits per direction (mean) | Wall time (min) |
|---|---|---|---|---|---|
| S | 2.600–2.930 (11) | 5.12 | 5.84e+04 / 8.78e+04 | 1.6e+04 | 0.1 |
| Ku | 13.500–14.500 (11) | 2.07 | 3.57e+05 / 5.36e+05 | 9.81e+04 | 0.2 |

## RCS at the band centre (HH = VV at the first bounce, dBsm)

| Band | f (GHz) | Nose (az 0, el 0) | Max (az, el) | Median (solid angle) | Min |
|---|---|---|---|---|---|
| S | 2.765 | -9.0 | 11.0 (91°, -36°) | -8.2 | -48.0 |
| Ku | 14.000 | 8.6 | 19.3 (90°, 0°) | -9.2 | -45.8 |

Maps: `US_S1_S_HH.png`, `US_S1_S_VV.png`, `US_S1_Ku_HH.png`, `US_S1_Ku_VV.png`.
