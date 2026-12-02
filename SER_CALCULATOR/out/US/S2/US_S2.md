# S2 -- US: shooting and bouncing rays, physical optics at every hit, up to 3 bounces

SER_CALCULATOR 0.7.0; 2026-12-02 23:08; mesh `out/US/S0/US_mesh.npz` (286614 triangles); frame (x_s, y_s, z_s) = (+Z, +X, +Y) of the OBJ (ship frame), H = e_az, V = e_el; symmetries used: mirror el -> -el (plane nose / az 90); materials: perfect conductor everywhere; GPU (NVIDIA Warp); bands computed in this run: S, Ku.

Directions: 106185, of which 52611 computed; total 4.6 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean) | Contributing hits per direction, by bounce (mean) | Time (min) |
|---|---|---|---|---|---|
| S | 2.600–2.930 (11) | 5.12 | 5.44e+04 | 1.66e+04 / 2.61e+03 / 1.18e+03 | 0.88 |
| Ku | 13.500–14.500 (11) | 2.07 | 3.32e+05 | 1.02e+05 / 1.6e+04 / 7.2e+03 | 3.16 |

## Share of the bounce orders (power averaged over the sphere, solid angle, all frequencies, HH + VV + HV + VH)

| Band | bounce 1 | bounce 2 | bounce 3 | total / bounce 1 (dB, ratio) |
|---|---|---|---|---|
| S | 87.7 % | 9.9 % | 2.3 % | +0.52 |
| Ku | 73.5 % | 19.0 % | 7.5 % | +1.32 |

## RCS at the band center (dBsm; median = solid-angle weighted)

| Band | f (GHz) | Pol | Nose (az 0, el 0) | Max (az, el) | Median | Median S1 part (bounce 1) |
|---|---|---|---|---|---|---|
| S | 2.765 | HH | -9.5 | 11.4 (91°, -36°) | -7.7 | -8.2 |
| S | 2.765 | VV | -9.8 | 11.8 (91°, -36°) | -7.4 | -8.2 |
| S | 2.765 | HV | -38.9 | -5.2 (23°, -22°) | -21.5 | -175.6 |
| Ku | 14.000 | HH | 9.0 | 19.3 (90°, 0°) | -6.8 | -9.2 |
| Ku | 14.000 | VV | 8.7 | 20.1 (90°, 0°) | -6.8 | -9.2 |
| Ku | 14.000 | HV | -37.7 | 0.5 (17°, -17°) | -17.7 | -177.5 |

## Reciprocity (monostatic: HV = VH; physics.reciprocity = average)

| Band | raw max |HV - VH| / max |S| (computed directions, before the rule) | after the rule (every direction) |
|---|---|---|
| S | 9.47e-02 | 1.14e-16 |
| Ku | 4.81e-02 | 1.65e-16 |

Maps: `US_S2_S_HH.png`, `US_S2_S_VV.png`, `US_S2_S_HV.png`, `US_S2_Ku_HH.png`, `US_S2_Ku_VV.png`, `US_S2_Ku_HV.png`.
