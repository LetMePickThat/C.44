# S2 -- US: shooting and bouncing rays, physical optics at every hit, up to 3 bounces

SER_CALCULATOR 0.6.1; 2026-11-30 22:48; mesh `out/S0/US_mesh.npz` (167498 triangles); frame (x_s, y_s, z_s) = (+Y, +Z, +X) of the OBJ, H = e_az, V = e_el; symmetries used: mirror x -> -x (YZ plane); GPU (NVIDIA Warp).

Directions: 70185, of which 34785 computed; total 1.6 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean) | Contributing hits per direction, by bounce (mean) | Time (min) |
|---|---|---|---|---|---|
| S | 2.600–2.930 (11) | 5.12 | 5.84e+04 | 1.6e+04 / 2.62e+03 / 1.11e+03 | 0.32 |
| Ku | 13.500–14.500 (11) | 2.07 | 3.57e+05 | 9.81e+04 / 1.6e+04 / 6.82e+03 | 0.96 |

## Share of the bounce orders (power averaged over the sphere, solid angle, all frequencies, HH + VV + HV + VH)

| Band | bounce 1 | bounce 2 | bounce 3 | total / bounce 1 (dB, ratio) |
|---|---|---|---|---|
| S | 87.2 % | 10.2 % | 2.6 % | +0.56 |
| Ku | 67.6 % | 21.4 % | 11.0 % | +1.65 |

## RCS at the band centre (dBsm; median = solid-angle weighted)

| Band | f (GHz) | Pol | Nose (az 0, el 0) | Max (az, el) | Median | Median S1 part (bounce 1) |
|---|---|---|---|---|---|---|
| S | 2.765 | HH | -8.9 | 11.9 (91°, -37°) | -7.6 | -8.2 |
| S | 2.765 | VV | -10.0 | 12.2 (91°, -36°) | -7.4 | -8.2 |
| S | 2.765 | HV | -97.7 | -4.9 (336°, -21°) | -21.3 | -175.8 |
| Ku | 14.000 | HH | 8.8 | 18.2 (0°, -90°) | -6.2 | -9.2 |
| Ku | 14.000 | VV | 8.6 | 20.1 (90°, 0°) | -6.2 | -9.2 |
| Ku | 14.000 | HV | -79.5 | 1.5 (17°, -17°) | -16.4 | -177.7 |

## Reciprocity (monostatic: HV = VH; physics.reciprocity = average)

| Band | raw max |HV - VH| / max |S| (computed directions, before the rule) | after the rule (every direction) |
|---|---|---|
| S | 9.66e-02 | 1.21e-16 |
| Ku | 6.31e-02 | 1.75e-16 |

Maps: `US_S2_S_HH.png`, `US_S2_S_VV.png`, `US_S2_S_HV.png`, `US_S2_Ku_HH.png`, `US_S2_Ku_VV.png`, `US_S2_Ku_HV.png`.
