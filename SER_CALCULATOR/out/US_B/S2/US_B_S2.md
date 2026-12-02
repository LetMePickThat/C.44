# S2 -- US_B: shooting and bouncing rays, physical optics at every hit, up to 3 bounces

SER_CALCULATOR 0.7.0; 2026-12-02 23:14; mesh `out/US_B/S0/US_B_mesh.npz` (531906 triangles); frame (x_s, y_s, z_s) = (+Z, +X, +Y) of the OBJ (ship frame), H = e_az, V = e_el; symmetries used: mirror el -> -el (plane nose / az 90); materials: perfect conductor everywhere; GPU (NVIDIA Warp); bands computed in this run: S, Ku.

Directions: 106185, of which 52611 computed; total 3.7 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean) | Contributing hits per direction, by bounce (mean) | Time (min) |
|---|---|---|---|---|---|
| S | 2.600–2.930 (11) | 5.12 | 4.21e+04 | 2.75e+04 / 2.63e+03 / 1.13e+03 | 0.67 |
| Ku | 13.500–14.500 (11) | 2.07 | 2.57e+05 | 1.68e+05 / 1.61e+04 / 6.94e+03 | 2.53 |

## Share of the bounce orders (power averaged over the sphere, solid angle, all frequencies, HH + VV + HV + VH)

| Band | bounce 1 | bounce 2 | bounce 3 | total / bounce 1 (dB, ratio) |
|---|---|---|---|---|
| S | 92.1 % | 6.3 % | 1.6 % | +0.35 |
| Ku | 81.8 % | 13.1 % | 5.1 % | +0.88 |

## RCS at the band center (dBsm; median = solid-angle weighted)

| Band | f (GHz) | Pol | Nose (az 0, el 0) | Max (az, el) | Median | Median S1 part (bounce 1) |
|---|---|---|---|---|---|---|
| S | 2.765 | HH | -3.9 | 19.8 (342°, -89°) | -9.0 | -10.3 |
| S | 2.765 | VV | -3.7 | 20.0 (90°, 0°) | -9.2 | -10.3 |
| S | 2.765 | HV | -38.9 | -3.9 (305°, -88°) | -22.0 | -176.0 |
| Ku | 14.000 | HH | 8.3 | 28.4 (98°, -89°) | -7.5 | -10.8 |
| Ku | 14.000 | VV | 7.9 | 28.7 (97°, -89°) | -7.6 | -10.8 |
| Ku | 14.000 | HV | -44.4 | 0.4 (343°, -17°) | -18.2 | -178.0 |

## Reciprocity (monostatic: HV = VH; physics.reciprocity = average)

| Band | raw max |HV - VH| / max |S| (computed directions, before the rule) | after the rule (every direction) |
|---|---|---|
| S | 8.25e-02 | 1.78e-16 |
| Ku | 3.06e-02 | 2.00e-16 |

Maps: `US_B_S2_S_HH.png`, `US_B_S2_S_VV.png`, `US_B_S2_S_HV.png`, `US_B_S2_Ku_HH.png`, `US_B_S2_Ku_VV.png`, `US_B_S2_Ku_HV.png`.
