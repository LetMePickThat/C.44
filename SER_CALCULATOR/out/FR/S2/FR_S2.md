# S2 -- FR: shooting and bouncing rays, physical optics at every hit, up to 3 bounces

SER_CALCULATOR 0.7.0; 2026-12-02 22:57; mesh `out/FR/S0/FR_mesh.npz` (249734 triangles); frame (x_s, y_s, z_s) = (+Z, +X, +Y) of the OBJ (ship frame), H = e_az, V = e_el; symmetries used: mirror el -> -el (plane nose / az 90), mirror az -> -az (plane nose / el 90), mirror az 90 <-> el 90 (diagonal plane), rotation 180 deg about the nose, rotation 90 deg about the nose; materials (models/<model>.materials.json): aluminium 0.02523 m², cfrp 0.4372 m², gfrp 0.419 m², gold_canopy 0.0009403 m², ir_mirror 0.04579 m², ram_generic 1.162 m²; GPU (NVIDIA Warp); bands computed in this run: S, Ku.

Directions: 106185, of which 21717 computed; total 1.5 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean) | Contributing hits per direction, by bounce (mean) | Time (min) |
|---|---|---|---|---|---|
| S | 2.600–2.930 (11) | 5.12 | 2.46e+04 | 1.38e+04 / 1.75e+03 / 314 | 0.18 |
| Ku | 13.500–14.500 (11) | 2.07 | 1.5e+05 | 8.48e+04 / 1.07e+04 / 1.93e+03 | 0.75 |

## Share of the bounce orders (power averaged over the sphere, solid angle, all frequencies, HH + VV + HV + VH)

| Band | bounce 1 | bounce 2 | bounce 3 | total / bounce 1 (dB, ratio) |
|---|---|---|---|---|
| S | 80.4 % | 17.5 % | 2.1 % | +1.08 |
| Ku | 65.2 % | 27.3 % | 7.5 % | +1.80 |

## RCS at the band center (dBsm; median = solid-angle weighted)

| Band | f (GHz) | Pol | Nose (az 0, el 0) | Max (az, el) | Median | Median S1 part (bounce 1) |
|---|---|---|---|---|---|---|
| S | 2.765 | HH | -3.7 | 0.6 (83°, -76°) | -11.8 | -13.0 |
| S | 2.765 | VV | -3.7 | 0.5 (88°, -52°) | -11.8 | -13.0 |
| S | 2.765 | HV | -114.2 | -7.5 (148°, -35°) | -29.7 | -39.5 |
| Ku | 14.000 | HH | 7.2 | 7.8 (180°, 0°) | -11.5 | -13.1 |
| Ku | 14.000 | VV | 7.2 | 7.8 (180°, 0°) | -11.3 | -13.0 |
| Ku | 14.000 | HV | -67.8 | 3.6 (175°, -5°) | -28.1 | -42.2 |

## Reciprocity (monostatic: HV = VH; physics.reciprocity = average)

| Band | raw max |HV - VH| / max |S| (computed directions, before the rule) | after the rule (every direction) |
|---|---|---|
| S | 7.31e-02 | 1.32e-16 |
| Ku | 5.61e-02 | 1.41e-16 |

Maps: `FR_S2_S_HH.png`, `FR_S2_S_VV.png`, `FR_S2_S_HV.png`, `FR_S2_Ku_HH.png`, `FR_S2_Ku_VV.png`, `FR_S2_Ku_HV.png`.
