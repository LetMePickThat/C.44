# S2 -- FR: shooting and bouncing rays, physical optics at every hit, up to 3 bounces

SER_CALCULATOR 0.7.0; 2026-11-30 23:57; mesh `out/S0/FR_mesh.npz` (249734 triangles); frame (x_s, y_s, z_s) = (+Y, +Z, +X) of the OBJ, H = e_az, V = e_el; symmetries used: mirror x -> -x (YZ plane), mirror z -> -z (XY plane), mirror x <-> z (diagonal plane), rotation 180 deg about Y, rotation 90 deg about Y; GPU (NVIDIA Warp).

Directions: 70185, of which 17244 computed; total 1.0 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean) | Contributing hits per direction, by bounce (mean) | Time (min) |
|---|---|---|---|---|---|
| S | 2.600–2.930 (11) | 5.12 | 2.56e+04 | 1.34e+04 / 1.82e+03 / 320 | 0.15 |
| Ku | 13.500–14.500 (11) | 2.07 | 1.56e+05 | 8.21e+04 / 1.11e+04 / 1.96e+03 | 0.54 |

## Share of the bounce orders (power averaged over the sphere, solid angle, all frequencies, HH + VV + HV + VH)

| Band | bounce 1 | bounce 2 | bounce 3 | total / bounce 1 (dB, ratio) |
|---|---|---|---|---|
| S | 87.8 % | 11.2 % | 1.0 % | +0.81 |
| Ku | 73.0 % | 23.7 % | 3.3 % | +1.41 |

## RCS at the band centre (dBsm; median = solid-angle weighted)

| Band | f (GHz) | Pol | Nose (az 0, el 0) | Max (az, el) | Median | Median S1 part (bounce 1) |
|---|---|---|---|---|---|---|
| S | 2.765 | HH | -0.5 | 9.1 (88°, -52°) | -7.6 | -9.1 |
| S | 2.765 | VV | -0.5 | 8.4 (86°, -72°) | -8.1 | -9.1 |
| S | 2.765 | HV | -103.2 | -5.6 (153°, -36°) | -21.3 | -176.4 |
| Ku | 14.000 | HH | 12.8 | 15.8 (180°, 0°) | -7.0 | -9.0 |
| Ku | 14.000 | VV | 12.7 | 15.8 (180°, 0°) | -6.9 | -9.0 |
| Ku | 14.000 | HV | -59.9 | 4.3 (175°, -5°) | -18.2 | -177.4 |

## Reciprocity (monostatic: HV = VH; physics.reciprocity = average)

| Band | raw max |HV - VH| / max |S| (computed directions, before the rule) | after the rule (every direction) |
|---|---|---|
| S | 1.03e-01 | 1.38e-16 |
| Ku | 9.28e-02 | 1.40e-16 |

Maps: `FR_S2_S_HH.png`, `FR_S2_S_VV.png`, `FR_S2_S_HV.png`, `FR_S2_Ku_HH.png`, `FR_S2_Ku_VV.png`, `FR_S2_Ku_HV.png`.
