# S2 -- FR_B: shooting and bouncing rays, physical optics at every hit, up to 3 bounces

SER_CALCULATOR 0.6.1; 2026-11-30 22:46; mesh `out/S0/FR_B_mesh.npz` (98072 triangles); frame (x_s, y_s, z_s) = (+Y, +Z, +X) of the OBJ, H = e_az, V = e_el; symmetries used: mirror x -> -x (YZ plane), mirror z -> -z (XY plane), mirror x <-> z (diagonal plane), rotation 180 deg about Y, rotation 90 deg about Y; GPU (NVIDIA Warp).

Directions: 70185, of which 17244 computed; total 0.9 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean) | Contributing hits per direction, by bounce (mean) | Time (min) |
|---|---|---|---|---|---|
| S | 2.600–2.930 (11) | 5.12 | 5.33e+04 | 2.4e+04 / 2.07e+03 / 326 | 0.15 |
| Ku | 13.500–14.500 (11) | 2.07 | 3.25e+05 | 1.47e+05 / 1.27e+04 / 2e+03 | 0.48 |

## Share of the bounce orders (power averaged over the sphere, solid angle, all frequencies, HH + VV + HV + VH)

| Band | bounce 1 | bounce 2 | bounce 3 | total / bounce 1 (dB, ratio) |
|---|---|---|---|---|
| S | 92.0 % | 7.4 % | 0.6 % | +0.55 |
| Ku | 77.9 % | 19.6 % | 2.5 % | +1.08 |

## RCS at the band centre (dBsm; median = solid-angle weighted)

| Band | f (GHz) | Pol | Nose (az 0, el 0) | Max (az, el) | Median | Median S1 part (bounce 1) |
|---|---|---|---|---|---|---|
| S | 2.765 | HH | -1.1 | 14.7 (89°, -73°) | -7.3 | -8.7 |
| S | 2.765 | VV | -1.1 | 14.2 (89°, -73°) | -7.7 | -8.7 |
| S | 2.765 | HV | -112.5 | -5.9 (210°, 38°) | -20.7 | -175.6 |
| Ku | 14.000 | HH | 12.5 | 18.9 (89°, -56°) | -6.2 | -8.3 |
| Ku | 14.000 | VV | 12.5 | 18.3 (89°, -58°) | -6.1 | -8.3 |
| Ku | 14.000 | HV | -87.6 | 3.5 (175°, -4°) | -17.3 | -176.1 |

## Reciprocity (monostatic: HV = VH; physics.reciprocity = average)

| Band | raw max |HV - VH| / max |S| (computed directions, before the rule) | after the rule (every direction) |
|---|---|---|
| S | 5.73e-02 | 1.66e-16 |
| Ku | 6.75e-02 | 6.54e-17 |

Maps: `FR_B_S2_S_HH.png`, `FR_B_S2_S_VV.png`, `FR_B_S2_S_HV.png`, `FR_B_S2_Ku_HH.png`, `FR_B_S2_Ku_VV.png`, `FR_B_S2_Ku_HV.png`.
