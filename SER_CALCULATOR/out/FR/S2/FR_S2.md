# S2 -- FR: shooting and bouncing rays, physical optics at every hit, up to 3 bounces

SER_CALCULATOR 0.8.0; 2026-12-03 15:52; mesh `out/FR/S0/FR_mesh.npz` (319594 triangles); frame (x_s, y_s, z_s) = (+Z, +X, +Y) of the OBJ (ship frame), H = e_az, V = e_el; symmetries used: mirror el -> -el (plane nose / az 90), mirror az -> -az (plane nose / el 90), mirror az 90 <-> el 90 (diagonal plane), rotation 180 deg about the nose, rotation 90 deg about the nose; materials (models/<model>.materials.json): carbon_carbon 0.4372 m², generic_metal 0.01091 m², gfrp 0.4196 m², gold_canopy 0.0009403 m², ir_mirror 0.04579 m², ram_generic 1.176 m²; GPU (NVIDIA Warp); bands computed in this run: Ku.

Directions: 1038240, of which 258661 computed; narrow-peak directions (ser/peaks.py): 0 edge circles (0 directions), per band Ku 0 (0 facet zones); total 20.3 min.

## Computation

| Band | Frequencies (GHz) | Ray spacing (mm) | Rays per direction (mean) | Contributing hits per direction, by bounce (mean) | Time (min) |
|---|---|---|---|---|---|
| Ku | 12.273–17.727 (11) | 1.67 | 2.46e+05 | 1.32e+05 / 1.78e+04 / 3.07e+03 | 17.64 |

## Share of the bounce orders (power averaged over the sphere, solid angle, all frequencies, HH + VV + HV + VH)

| Band | bounce 1 | bounce 2 | bounce 3 | total / bounce 1 (dB, ratio) |
|---|---|---|---|---|
| Ku | 64.4 % | 28.0 % | 7.6 % | +1.77 |

## RCS at the band center (dBsm; median = solid-angle weighted)

| Band | f (GHz) | Pol | Nose (az 0, el 0) | Max (az, el) | Median | Median S1 part (bounce 1) |
|---|---|---|---|---|---|---|
| Ku | 15.000 | HH | 5.4 | 7.1 (176°, -90°) | -11.9 | -13.1 |
| Ku | 15.000 | VV | 5.4 | 7.6 (112°, -88°) | -11.9 | -13.0 |
| Ku | 15.000 | HV | -66.3 | 4.5 (176°, -4°) | -27.9 | -42.2 |

## Reciprocity (monostatic: HV = VH; physics.reciprocity = average)

| Band | raw max |HV - VH| / max |S| (computed directions, before the rule) | after the rule (every direction) |
|---|---|---|
| Ku | 6.19e-02 | 1.22e-16 |

Maps: `FR_S2_Ku_HH.png`, `FR_S2_Ku_VV.png`, `FR_S2_Ku_HV.png`.
