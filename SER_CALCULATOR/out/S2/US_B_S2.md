# S2 -- US_B: shooting and bouncing rays, physical optics at every hit, up to 3 bounces

SER_CALCULATOR 0.6.1; 2026-11-30 22:50; mesh `out/S0/US_B_mesh.npz` (274502 triangles); frame (x_s, y_s, z_s) = (+Y, +Z, +X) of the OBJ, H = e_az, V = e_el; symmetries used: mirror x -> -x (YZ plane); GPU (NVIDIA Warp).

Directions: 70185, of which 34785 computed; total 1.9 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean) | Contributing hits per direction, by bounce (mean) | Time (min) |
|---|---|---|---|---|---|
| S | 2.600–2.930 (11) | 5.12 | 4.51e+04 | 2.58e+04 / 2.64e+03 / 1.13e+03 | 0.35 |
| Ku | 13.500–14.500 (11) | 2.07 | 2.76e+05 | 1.58e+05 / 1.62e+04 / 6.9e+03 | 1.19 |

## Share of the bounce orders (power averaged over the sphere, solid angle, all frequencies, HH + VV + HV + VH)

| Band | bounce 1 | bounce 2 | bounce 3 | total / bounce 1 (dB, ratio) |
|---|---|---|---|---|
| S | 91.8 % | 6.5 % | 1.8 % | +0.37 |
| Ku | 78.7 % | 13.8 % | 7.5 % | +1.02 |

## RCS at the band centre (dBsm; median = solid-angle weighted)

| Band | f (GHz) | Pol | Nose (az 0, el 0) | Max (az, el) | Median | Median S1 part (bounce 1) |
|---|---|---|---|---|---|---|
| S | 2.765 | HH | -4.1 | 19.9 (14°, -89°) | -8.9 | -10.3 |
| S | 2.765 | VV | -3.9 | 19.9 (67°, -89°) | -9.2 | -10.3 |
| S | 2.765 | HV | -54.9 | -3.1 (317°, -89°) | -21.9 | -176.3 |
| Ku | 14.000 | HH | 8.1 | 28.7 (97°, -89°) | -7.1 | -10.8 |
| Ku | 14.000 | VV | 7.9 | 28.9 (97°, -89°) | -7.1 | -10.8 |
| Ku | 14.000 | HV | -88.5 | 3.3 (45°, -90°) | -17.8 | -178.3 |

## Reciprocity (monostatic: HV = VH; physics.reciprocity = average)

| Band | raw max |HV - VH| / max |S| (computed directions, before the rule) | after the rule (every direction) |
|---|---|---|
| S | 7.31e-02 | 1.84e-16 |
| Ku | 3.00e-02 | 2.01e-16 |

Maps: `US_B_S2_S_HH.png`, `US_B_S2_S_VV.png`, `US_B_S2_S_HV.png`, `US_B_S2_Ku_HH.png`, `US_B_S2_Ku_VV.png`, `US_B_S2_Ku_HV.png`.
