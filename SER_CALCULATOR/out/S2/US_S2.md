# S2 -- US: shooting and bouncing rays, physical optics at every hit, up to 3 bounces

SER_CALCULATOR 0.7.0; 2026-12-01 09:22; mesh `out/S0/US_mesh.npz` (286614 triangles); frame (x_s, y_s, z_s) = (+Y, +Z, +X) of the OBJ, H = e_az, V = e_el; symmetries used: mirror x -> -x (YZ plane); GPU (NVIDIA Warp).

Directions: 70185, of which 34785 computed; total 3.4 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean) | Contributing hits per direction, by bounce (mean) | Time (min) |
|---|---|---|---|---|---|
| S | 2.600–2.930 (11) | 5.12 | 5.84e+04 | 1.6e+04 / 2.62e+03 / 1.12e+03 | 0.69 |
| Ku | 13.500–14.500 (11) | 2.07 | 3.57e+05 | 9.82e+04 / 1.61e+04 / 6.84e+03 | 2.31 |

## Share of the bounce orders (power averaged over the sphere, solid angle, all frequencies, HH + VV + HV + VH)

| Band | bounce 1 | bounce 2 | bounce 3 | total / bounce 1 (dB, ratio) |
|---|---|---|---|---|
| S | 87.7 % | 9.9 % | 2.4 % | +0.52 |
| Ku | 73.5 % | 19.0 % | 7.5 % | +1.32 |

## RCS at the band centre (dBsm; median = solid-angle weighted)

| Band | f (GHz) | Pol | Nose (az 0, el 0) | Max (az, el) | Median | Median S1 part (bounce 1) |
|---|---|---|---|---|---|---|
| S | 2.765 | HH | -9.5 | 11.5 (91°, -36°) | -7.6 | -8.2 |
| S | 2.765 | VV | -9.8 | 11.8 (91°, -36°) | -7.3 | -8.2 |
| S | 2.765 | HV | -38.9 | -4.7 (23°, -22°) | -21.4 | -175.8 |
| Ku | 14.000 | HH | 9.0 | 19.3 (90°, 0°) | -6.8 | -9.2 |
| Ku | 14.000 | VV | 8.7 | 20.1 (90°, 0°) | -6.9 | -9.2 |
| Ku | 14.000 | HV | -38.3 | 0.5 (17°, -17°) | -17.7 | -177.8 |

## Reciprocity (monostatic: HV = VH; physics.reciprocity = average)

| Band | raw max |HV - VH| / max |S| (computed directions, before the rule) | after the rule (every direction) |
|---|---|---|
| S | 9.02e-02 | 1.20e-16 |
| Ku | 5.06e-02 | 1.65e-16 |

Maps: `US_S2_S_HH.png`, `US_S2_S_VV.png`, `US_S2_S_HV.png`, `US_S2_Ku_HH.png`, `US_S2_Ku_VV.png`, `US_S2_Ku_HV.png`.
