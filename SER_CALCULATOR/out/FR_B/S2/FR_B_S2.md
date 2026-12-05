# S2 -- FR_B: shooting and bouncing rays, physical optics at every hit, up to 3 bounces

SER_CALCULATOR 0.8.0; 2026-12-05 02:44; mesh `out/FR_B/S0/FR_B_mesh.npz` (414988 triangles); frame (x_s, y_s, z_s) = (+Z, +X, +Y) of the OBJ (ship frame), H = e_az, V = e_el; symmetries used: mirror el -> -el (plane nose / az 90), mirror az -> -az (plane nose / el 90), mirror az 90 <-> el 90 (diagonal plane), rotation 180 deg about the nose, rotation 90 deg about the nose; materials (models/<model>.materials.json): c_sic 0.1419 m², carbon_carbon 0.4372 m², cfrp 0.1263 m², generic_metal 0.08055 m², gfrp 0.4631 m², gold_canopy 0.0009402 m², ir_mirror 0.04579 m², ram_generic 2.388 m²; GPU (NVIDIA Warp); bands computed in this run: S, C, X, Ku.

Directions: 1038240, of which 258661 computed; narrow-peak directions (ser/peaks.py): 0 edge circles (0 directions), per band S 0 (0 facet zones), C 0 (0 facet zones), X 0 (0 facet zones), Ku 0 (0 facet zones); total 115.4 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean) | Contributing hits per direction, by bounce (mean) | Time (min) |
|---|---|---|---|---|---|
| S | 2.091–3.909 (11) | 3.75 | 1.02e+05 | 4.71e+04 / 9.74e+03 / 3.63e+03 | 14.08 |
| C | 4.182–7.818 (11) | 3.75 | 1.02e+05 | 4.71e+04 / 9.74e+03 / 3.63e+03 | 14.08 |
| X | 8.182–11.818 (11) | 2.50 | 2.28e+05 | 1.06e+05 / 2.19e+04 / 8.18e+03 | 26.68 |
| Ku | 12.273–17.727 (11) | 1.67 | 5.13e+05 | 2.39e+05 / 4.93e+04 / 1.84e+04 | 50.51 |

## Share of the bounce orders (power averaged over the sphere, solid angle, all frequencies, HH + VV + HV + VH)

| Band | bounce 1 | bounce 2 | bounce 3 | total / bounce 1 (dB, ratio) |
|---|---|---|---|---|
| S | 76.7 % | 20.0 % | 3.3 % | +1.20 |
| C | 70.5 % | 24.8 % | 4.7 % | +1.34 |
| X | 63.6 % | 30.2 % | 6.2 % | +1.63 |
| Ku | 64.3 % | 29.0 % | 6.7 % | +1.77 |

## RCS at the band center (dBsm; median = solid-angle weighted)

| Band | f (GHz) | Pol | Nose (az 0, el 0) | Max (az, el) | Median | Median S1 part (bounce 1) |
|---|---|---|---|---|---|---|
| S | 3.000 | HH | -4.5 | 7.0 (180°, -90°) | -11.4 | -12.7 |
| S | 3.000 | VV | -4.4 | 7.0 (90°, -1°) | -11.1 | -12.6 |
| S | 3.000 | HV | -56.3 | -7.0 (149°, -28°) | -26.5 | -38.6 |
| C | 6.000 | HH | -2.6 | 6.9 (112°, -89°) | -11.1 | -12.4 |
| C | 6.000 | VV | -2.7 | 7.1 (101°, -89°) | -11.1 | -12.3 |
| C | 6.000 | HV | -59.4 | 3.3 (12°, -69°) | -25.7 | -38.4 |
| X | 10.000 | HH | -12.1 | 8.3 (142°, -89°) | -10.6 | -12.8 |
| X | 10.000 | VV | -12.2 | 8.5 (149°, -89°) | -10.8 | -12.7 |
| X | 10.000 | HV | -43.0 | 0.7 (174°, -6°) | -26.1 | -39.3 |
| Ku | 15.000 | HH | 5.5 | 11.2 (109°, -88°) | -10.6 | -12.2 |
| Ku | 15.000 | VV | 5.5 | 11.3 (90°, -2°) | -10.6 | -12.1 |
| Ku | 15.000 | HV | -41.0 | 4.6 (176°, -5°) | -25.3 | -39.9 |

## Reciprocity (monostatic: HV = VH; physics.reciprocity = average)

| Band | raw max |HV - VH| / max |S| (computed directions, before the rule) | after the rule (every direction) |
|---|---|---|
| S | 1.92e-01 | 1.33e-16 |
| C | 3.80e-01 | 1.15e-16 |
| X | 6.25e-01 | 6.42e-17 |
| Ku | 1.99e-01 | 1.03e-16 |

Maps: `FR_B_S2_S_HH.png`, `FR_B_S2_S_VV.png`, `FR_B_S2_S_HV.png`, `FR_B_S2_C_HH.png`, `FR_B_S2_C_VV.png`, `FR_B_S2_C_HV.png`, `FR_B_S2_X_HH.png`, `FR_B_S2_X_VV.png`, `FR_B_S2_X_HV.png`, `FR_B_S2_Ku_HH.png`, `FR_B_S2_Ku_VV.png`, `FR_B_S2_Ku_HV.png`.
