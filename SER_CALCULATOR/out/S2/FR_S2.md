# S2 -- FR: shooting and bouncing rays, physical optics at every hit, up to 3 bounces

SER_CALCULATOR 0.7.0; 2026-12-02 00:37; mesh `out/S0/FR_mesh.npz` (249734 triangles); frame (x_s, y_s, z_s) = (+Z, +X, +Y) of the OBJ (ship frame), H = e_az, V = e_el; symmetries used: mirror el -> -el (plane nose / az 90), mirror az -> -az (plane nose / el 90), mirror az 90 <-> el 90 (diagonal plane), rotation 180 deg about the nose, rotation 90 deg about the nose; materials (models/<model>.materials.json): aluminium 2.044 m², ir_mirror 0.04579 m²; GPU (NVIDIA Warp); bands computed in this run: S, Ku.

Directions: 106185, of which 21717 computed; total 1.5 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean) | Contributing hits per direction, by bounce (mean) | Time (min) |
|---|---|---|---|---|---|
| S | 2.600–2.930 (11) | 5.12 | 2.46e+04 | 1.38e+04 / 1.74e+03 / 310 | 0.19 |
| Ku | 13.500–14.500 (11) | 2.07 | 1.5e+05 | 8.48e+04 / 1.07e+04 / 1.91e+03 | 0.75 |

## Share of the bounce orders (power averaged over the sphere, solid angle, all frequencies, HH + VV + HV + VH)

| Band | bounce 1 | bounce 2 | bounce 3 | total / bounce 1 (dB, ratio) |
|---|---|---|---|---|
| S | 87.9 % | 11.1 % | 1.0 % | +0.80 |
| Ku | 73.0 % | 23.7 % | 3.3 % | +1.41 |

## RCS at the band center (dBsm; median = solid-angle weighted)

| Band | f (GHz) | Pol | Nose (az 0, el 0) | Max (az, el) | Median | Median S1 part (bounce 1) |
|---|---|---|---|---|---|---|
| S | 2.765 | HH | -0.5 | 9.1 (89°, -39°) | -7.7 | -9.1 |
| S | 2.765 | VV | -0.5 | 8.4 (86°, -71°) | -8.1 | -9.1 |
| S | 2.765 | HV | -99.7 | -5.6 (208°, -35°) | -21.3 | -162.5 |
| Ku | 14.000 | HH | 12.8 | 15.8 (180°, 0°) | -7.0 | -9.0 |
| Ku | 14.000 | VV | 12.7 | 15.8 (180°, 0°) | -7.0 | -9.0 |
| Ku | 14.000 | HV | -60.1 | 4.4 (185°, -5°) | -18.2 | -156.9 |

## Reciprocity (monostatic: HV = VH; physics.reciprocity = average)

| Band | raw max |HV - VH| / max |S| (computed directions, before the rule) | after the rule (every direction) |
|---|---|---|
| S | 1.02e-01 | 1.34e-16 |
| Ku | 8.93e-02 | 1.22e-16 |

Maps: `FR_S2_S_HH.png`, `FR_S2_S_VV.png`, `FR_S2_S_HV.png`, `FR_S2_Ku_HH.png`, `FR_S2_Ku_VV.png`, `FR_S2_Ku_HV.png`.
