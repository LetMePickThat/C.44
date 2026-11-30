# S2 -- FR: shooting and bouncing rays, physical optics at every hit, up to 3 bounces

SER_CALCULATOR 0.6.1; 2026-11-30 22:45; mesh `out/S0/FR_mesh.npz` (88988 triangles); frame (x_s, y_s, z_s) = (+Y, +Z, +X) of the OBJ, H = e_az, V = e_el; symmetries used: mirror x -> -x (YZ plane), mirror z -> -z (XY plane), mirror x <-> z (diagonal plane), rotation 180 deg about Y, rotation 90 deg about Y; GPU (NVIDIA Warp).

Directions: 70185, of which 17244 computed; total 0.7 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean) | Contributing hits per direction, by bounce (mean) | Time (min) |
|---|---|---|---|---|---|
| S | 2.600–2.930 (11) | 5.12 | 2.56e+04 | 1.34e+04 / 1.78e+03 / 307 | 0.10 |
| Ku | 13.500–14.500 (11) | 2.07 | 1.56e+05 | 8.2e+04 / 1.09e+04 / 1.88e+03 | 0.34 |

## Share of the bounce orders (power averaged over the sphere, solid angle, all frequencies, HH + VV + HV + VH)

| Band | bounce 1 | bounce 2 | bounce 3 | total / bounce 1 (dB, ratio) |
|---|---|---|---|---|
| S | 87.5 % | 11.4 % | 1.1 % | +0.86 |
| Ku | 71.4 % | 25.1 % | 3.5 % | +1.50 |

## RCS at the band centre (dBsm; median = solid-angle weighted)

| Band | f (GHz) | Pol | Nose (az 0, el 0) | Max (az, el) | Median | Median S1 part (bounce 1) |
|---|---|---|---|---|---|---|
| S | 2.765 | HH | -1.1 | 9.2 (84°, -74°) | -7.6 | -9.1 |
| S | 2.765 | VV | -1.1 | 8.7 (276°, -76°) | -8.1 | -9.1 |
| S | 2.765 | HV | -112.6 | -5.7 (151°, -35°) | -21.2 | -176.3 |
| Ku | 14.000 | HH | 12.5 | 15.8 (180°, 0°) | -7.0 | -9.1 |
| Ku | 14.000 | VV | 12.5 | 15.8 (180°, 0°) | -6.9 | -9.1 |
| Ku | 14.000 | HV | -95.1 | 3.2 (175°, -5°) | -18.0 | -177.4 |

## Reciprocity (monostatic: HV = VH; physics.reciprocity = average)

| Band | raw max |HV - VH| / max |S| (computed directions, before the rule) | after the rule (every direction) |
|---|---|---|
| S | 1.08e-01 | 1.35e-16 |
| Ku | 9.70e-02 | 1.24e-16 |

Maps: `FR_S2_S_HH.png`, `FR_S2_S_VV.png`, `FR_S2_S_HV.png`, `FR_S2_Ku_HH.png`, `FR_S2_Ku_VV.png`, `FR_S2_Ku_HV.png`.
