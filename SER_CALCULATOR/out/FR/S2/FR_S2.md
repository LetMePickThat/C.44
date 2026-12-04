# S2 -- FR: shooting and bouncing rays, physical optics at every hit, up to 3 bounces

SER_CALCULATOR 0.8.0; 2026-12-04 01:51; mesh `out/FR/S0/FR_mesh.npz` (319594 triangles); frame (x_s, y_s, z_s) = (+Z, +X, +Y) of the OBJ (ship frame), H = e_az, V = e_el; symmetries used: mirror el -> -el (plane nose / az 90), mirror az -> -az (plane nose / el 90), mirror az 90 <-> el 90 (diagonal plane), rotation 180 deg about the nose, rotation 90 deg about the nose; materials (models/<model>.materials.json): c_sic 0.1419 m², carbon_carbon 0.2953 m², cfrp 0.0467 m², generic_metal 0.01062 m², gfrp 0.4199 m², gold_canopy 0.0009403 m², ir_mirror 0.04579 m², ram_generic 1.13 m²; GPU (NVIDIA Warp); bands computed in this run: S, C, X, Ku.

Directions: 1038240, of which 258661 computed; narrow-peak directions (ser/peaks.py): 0 edge circles (0 directions), per band S 0 (0 facet zones), C 0 (0 facet zones), X 0 (0 facet zones), Ku 0 (0 facet zones); total 88.3 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean) | Contributing hits per direction, by bounce (mean) | Time (min) |
|---|---|---|---|---|---|
| S | 2.091–3.909 (11) | 3.75 | 4.88e+04 | 2.61e+04 / 8.54e+03 / 3.47e+03 | 10.22 |
| C | 4.182–7.818 (11) | 3.75 | 4.88e+04 | 2.61e+04 / 8.54e+03 / 3.47e+03 | 10.22 |
| X | 8.182–11.818 (11) | 2.50 | 1.1e+05 | 5.88e+04 / 1.92e+04 / 7.8e+03 | 19.97 |
| Ku | 12.273–17.727 (11) | 1.67 | 2.46e+05 | 1.32e+05 / 4.32e+04 / 1.76e+04 | 37.53 |

## Share of the bounce orders (power averaged over the sphere, solid angle, all frequencies, HH + VV + HV + VH)

| Band | bounce 1 | bounce 2 | bounce 3 | total / bounce 1 (dB, ratio) |
|---|---|---|---|---|
| S | 71.5 % | 24.2 % | 4.2 % | +1.58 |
| C | 66.0 % | 28.5 % | 5.5 % | +1.62 |
| X | 60.3 % | 32.9 % | 6.8 % | +1.84 |
| Ku | 59.3 % | 33.0 % | 7.7 % | +2.10 |

## RCS at the band center (dBsm; median = solid-angle weighted)

| Band | f (GHz) | Pol | Nose (az 0, el 0) | Max (az, el) | Median | Median S1 part (bounce 1) |
|---|---|---|---|---|---|---|
| S | 3.000 | HH | -4.4 | 2.9 (179°, -89°) | -11.6 | -13.0 |
| S | 3.000 | VV | -4.4 | 2.9 (91°, 0°) | -11.2 | -13.0 |
| S | 3.000 | HV | -52.1 | -7.3 (212°, 28°) | -26.9 | -40.1 |
| C | 6.000 | HH | -2.9 | 2.9 (90°, 0°) | -11.4 | -12.7 |
| C | 6.000 | VV | -3.0 | 2.9 (180°, -90°) | -11.4 | -12.6 |
| C | 6.000 | HV | -47.1 | -4.6 (214°, -40°) | -25.9 | -39.8 |
| X | 10.000 | HH | -12.0 | 6.7 (91°, 0°) | -10.8 | -13.0 |
| X | 10.000 | VV | -12.1 | 6.8 (178°, -89°) | -11.0 | -12.9 |
| X | 10.000 | HV | -42.8 | 0.7 (174°, -6°) | -26.2 | -40.4 |
| Ku | 15.000 | HH | 5.6 | 8.7 (108°, -88°) | -11.1 | -12.6 |
| Ku | 15.000 | VV | 5.6 | 9.0 (110°, -88°) | -11.1 | -12.4 |
| Ku | 15.000 | HV | -41.0 | 4.5 (175°, -5°) | -25.5 | -41.0 |

## Reciprocity (monostatic: HV = VH; physics.reciprocity = average)

| Band | raw max |HV - VH| / max |S| (computed directions, before the rule) | after the rule (every direction) |
|---|---|---|
| S | 1.39e-01 | 1.03e-16 |
| C | 2.52e-01 | 1.80e-16 |
| X | 3.84e-01 | 1.29e-16 |
| Ku | 3.27e-01 | 1.10e-16 |

Maps: `FR_S2_S_HH.png`, `FR_S2_S_VV.png`, `FR_S2_S_HV.png`, `FR_S2_C_HH.png`, `FR_S2_C_VV.png`, `FR_S2_C_HV.png`, `FR_S2_X_HH.png`, `FR_S2_X_VV.png`, `FR_S2_X_HV.png`, `FR_S2_Ku_HH.png`, `FR_S2_Ku_VV.png`, `FR_S2_Ku_HV.png`.
