# S2 -- FR_B: shooting and bouncing rays, physical optics at every hit, up to 3 bounces

SER_CALCULATOR 0.7.0; 2026-12-02 23:02; mesh `out/FR_B/S0/FR_B_mesh.npz` (318034 triangles); frame (x_s, y_s, z_s) = (+Z, +X, +Y) of the OBJ (ship frame), H = e_az, V = e_el; symmetries used: mirror el -> -el (plane nose / az 90), mirror az -> -az (plane nose / el 90), mirror az 90 <-> el 90 (diagonal plane), rotation 180 deg about the nose, rotation 90 deg about the nose; materials: perfect conductor everywhere; GPU (NVIDIA Warp); bands computed in this run: S, Ku.

Directions: 106185, of which 21717 computed; total 1.7 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean) | Contributing hits per direction, by bounce (mean) | Time (min) |
|---|---|---|---|---|---|
| S | 2.600–2.930 (11) | 5.12 | 5e+04 | 2.5e+04 / 2.03e+03 / 339 | 0.22 |
| Ku | 13.500–14.500 (11) | 2.07 | 3.05e+05 | 1.53e+05 / 1.25e+04 / 2.1e+03 | 0.95 |

## Share of the bounce orders (power averaged over the sphere, solid angle, all frequencies, HH + VV + HV + VH)

| Band | bounce 1 | bounce 2 | bounce 3 | total / bounce 1 (dB, ratio) |
|---|---|---|---|---|
| S | 92.2 % | 7.2 % | 0.6 % | +0.53 |
| Ku | 79.2 % | 18.5 % | 2.3 % | +1.04 |

## RCS at the band center (dBsm; median = solid-angle weighted)

| Band | f (GHz) | Pol | Nose (az 0, el 0) | Max (az, el) | Median | Median S1 part (bounce 1) |
|---|---|---|---|---|---|---|
| S | 2.765 | HH | -0.5 | 14.8 (89°, -74°) | -7.2 | -8.7 |
| S | 2.765 | VV | -0.5 | 14.2 (89°, -72°) | -7.6 | -8.7 |
| S | 2.765 | HV | -99.7 | -5.9 (152°, -36°) | -20.6 | -175.5 |
| Ku | 14.000 | HH | 12.8 | 18.1 (89°, -55°) | -6.2 | -8.3 |
| Ku | 14.000 | VV | 12.8 | 18.0 (89°, -53°) | -6.1 | -8.3 |
| Ku | 14.000 | HV | -59.5 | 4.5 (174°, -5°) | -17.6 | -175.9 |

## Reciprocity (monostatic: HV = VH; physics.reciprocity = average)

| Band | raw max |HV - VH| / max |S| (computed directions, before the rule) | after the rule (every direction) |
|---|---|---|
| S | 5.60e-02 | 1.65e-16 |
| Ku | 7.19e-02 | 3.70e-17 |

Maps: `FR_B_S2_S_HH.png`, `FR_B_S2_S_VV.png`, `FR_B_S2_S_HV.png`, `FR_B_S2_Ku_HH.png`, `FR_B_S2_Ku_VV.png`, `FR_B_S2_Ku_HV.png`.
