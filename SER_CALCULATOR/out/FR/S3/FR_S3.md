# S3 -- FR: edge (fringe) correction added to S2

SER_CALCULATOR 0.8.0; 2026-12-03 19:30; method keller_minus_po; symmetries used: mirror el -> -el (plane nose / az 90), mirror az -> -az (plane nose / el 90), mirror az 90 <-> el 90 (diagonal plane), rotation 180 deg about the nose, rotation 90 deg about the nose; materials (models/<model>.materials.json): c_sic 0.1419 m², carbon_carbon 0.2953 m², cfrp 0.0467 m², generic_metal 0.01062 m², gfrp 0.4199 m², gold_canopy 0.0009403 m², ir_mirror 0.04579 m², ram_generic 1.13 m²; narrow-peak directions (ser/peaks.py): 0 edge circles (0 directions), per band S 0 (0 facet zones), Ku 0 (0 facet zones); GPU (NVIDIA Warp); total 34.36 min; bands computed in this run: S, Ku.

## Edges

Sharp convex edges (normals >= 30.0 deg apart): 26443 (158.8 m); open-sheet edges: 4002 (18.2 m). Left out: concave 23699, cracks 24, edges of more than two faces 0.

| Band | Piece length max (mm) | Pieces | Visible pieces per direction (mean) | Time (s) | Double diffraction: pairs | pairs used per direction (mean) | time (s) |
|---|---|---|---|---|---|---|---|
| S | 149.9 | 30445 | 9994 | 116.5 | 442602 | 3079 | 579.1 |
| Ku | 33.3 | 30609 | 10028 | 113.9 | 526368 | 15504 | 997.5 |

## Edges by material (fringe terms of a perfect conductor times w = (rho_a + rho_b) / 2, rho = -(gamma_TE + gamma_TM) / 2 at normal incidence; first-order approximation)

| Band | Faces | Length (m) | w at the band center | |w|^2 (dB) |
|---|---|---|---|---|
| S | c_sic / c_sic | 0.789 | +0.992 -0.008j | -0.07 |
| S | carbon_carbon (open sheet edge); carbon_carbon / carbon_carbon | 10.499 | +0.996 -0.004j | -0.04 |
| S | carbon_carbon / generic_metal | 1.497 | +0.998 -0.002j | -0.02 |
| S | cfrp / ram_generic | 0.859 | +0.666 -0.082j | -3.47 |
| S | generic_metal / gfrp | 4.765 | +0.537 +0.099j | -5.25 |
| S | generic_metal / ram_generic | 0.126 | +0.667 -0.080j | -3.45 |
| S | gfrp (open sheet edge); gfrp / gfrp | 79.481 | +0.074 +0.198j | -13.49 |
| S | gfrp / ir_mirror | 0.262 | +0.536 +0.099j | -5.27 |
| S | gfrp / ram_generic | 1.582 | +0.205 +0.019j | -13.75 |
| S | gold_canopy (open sheet edge) | 0.212 | +0.950 +0.000j | -0.45 |
| S | ir_mirror / ir_mirror | 0.915 | +0.997 +0.000j | -0.02 |
| S | ram_generic (open sheet edge); ram_generic / ram_generic | 75.991 | +0.335 -0.160j | -8.61 |
| Ku | c_sic / c_sic | 0.789 | +0.982 -0.018j | -0.16 |
| Ku | carbon_carbon (open sheet edge); carbon_carbon / carbon_carbon | 10.499 | +0.991 -0.009j | -0.08 |
| Ku | carbon_carbon / generic_metal | 1.497 | +0.995 -0.005j | -0.04 |
| Ku | cfrp / ram_generic | 0.859 | +0.626 +0.090j | -3.98 |
| Ku | generic_metal / gfrp; gfrp / ir_mirror | 5.027 | +0.805 +0.054j | -1.86 |
| Ku | generic_metal / ram_generic | 0.126 | +0.630 +0.094j | -3.92 |
| Ku | gfrp (open sheet edge); gfrp / gfrp | 79.481 | +0.611 +0.108j | -4.15 |
| Ku | gfrp / ram_generic | 1.582 | +0.435 +0.148j | -6.75 |
| Ku | gold_canopy (open sheet edge) | 0.212 | +0.950 +0.000j | -0.45 |
| Ku | ir_mirror / ir_mirror | 0.915 | +0.997 +0.000j | -0.02 |
| Ku | ram_generic (open sheet edge); ram_generic / ram_generic | 75.991 | +0.260 +0.187j | -9.88 |

## RCS at the band center, S2 vs S3 (dBsm; median = solid-angle weighted; edges alone = their own RCS)

| Band | Pol | Median S2 | Median S3 | 5 % quantile S2 | 5 % quantile S3 | Min S2 | Min S3 | Max S3 | Median edges alone | Median double diffraction alone |
|---|---|---|---|---|---|---|---|---|---|---|
| S | HH | -11.6 | -11.1 | -22.5 | -22.6 | -62.8 | -72.7 | 2.0 | -21.9 | -68.3 |
| S | VV | -11.2 | -10.8 | -22.8 | -22.3 | -74.7 | -63.9 | 3.1 | -21.2 | -66.7 |
| S | HV | -26.9 | -22.6 | -40.1 | -36.7 | -84.5 | -84.0 | -5.2 | -25.3 | -72.8 |
| Ku | HH | -11.1 | -11.0 | -22.8 | -22.7 | -62.9 | -75.2 | 9.1 | -27.9 | -53.0 |
| Ku | VV | -11.1 | -11.0 | -22.8 | -22.7 | -83.7 | -60.3 | 8.7 | -26.9 | -54.0 |
| Ku | HV | -25.5 | -24.3 | -38.6 | -37.4 | -93.2 | -82.2 | 4.6 | -32.3 | -57.8 |

## RCS against frequency, S3 (dBsm over the az / el grid, solid-angle weighted: mean of the power, median)

| Band | f (GHz) | Mean HH | Mean VV | Mean HV | Median HH | Median VV | Median HV |
|---|---|---|---|---|---|---|---|
| S | 2.091 | -8.4 | -7.7 | -16.7 | -10.3 | -10.4 | -21.0 |
| S | 2.273 | -8.7 | -8.0 | -17.0 | -11.0 | -10.4 | -21.1 |
| S | 2.455 | -9.0 | -8.1 | -17.2 | -11.1 | -10.7 | -21.2 |
| S | 2.636 | -9.0 | -7.9 | -17.4 | -11.1 | -10.6 | -21.8 |
| S | 2.818 | -9.1 | -8.0 | -17.7 | -11.1 | -10.7 | -22.2 |
| S | 3.000 | -9.0 | -8.4 | -17.6 | -11.1 | -10.8 | -22.6 |
| S | 3.182 | -8.8 | -7.9 | -17.3 | -11.0 | -10.6 | -22.2 |
| S | 3.364 | -8.9 | -8.1 | -17.1 | -10.8 | -10.2 | -22.3 |
| S | 3.545 | -9.1 | -8.4 | -17.5 | -11.0 | -10.4 | -22.4 |
| S | 3.727 | -9.2 | -8.7 | -18.1 | -10.9 | -10.6 | -22.7 |
| S | 3.909 | -8.9 | -8.4 | -18.0 | -10.9 | -10.5 | -22.7 |
| Ku | 12.273 | -8.4 | -8.1 | -16.9 | -11.5 | -11.3 | -24.6 |
| Ku | 12.818 | -8.4 | -8.3 | -16.8 | -11.5 | -11.4 | -24.5 |
| Ku | 13.364 | -7.9 | -8.0 | -16.7 | -11.0 | -10.9 | -24.4 |
| Ku | 13.909 | -7.6 | -7.6 | -16.7 | -10.7 | -10.6 | -24.4 |
| Ku | 14.455 | -7.8 | -7.7 | -16.4 | -10.9 | -10.9 | -24.3 |
| Ku | 15.000 | -7.7 | -7.8 | -16.3 | -11.0 | -11.0 | -24.3 |
| Ku | 15.545 | -7.3 | -7.4 | -16.0 | -11.1 | -11.0 | -24.1 |
| Ku | 16.091 | -7.1 | -7.0 | -15.9 | -10.7 | -10.6 | -24.1 |
| Ku | 16.636 | -7.2 | -7.0 | -15.8 | -10.4 | -10.2 | -23.8 |
| Ku | 17.182 | -7.0 | -7.0 | -15.6 | -10.3 | -10.2 | -23.6 |
| Ku | 17.727 | -6.4 | -6.5 | -15.5 | -10.2 | -10.0 | -23.4 |

Maps: `FR_S3_S_HH.png`, `FR_S3_S_VV.png`, `FR_S3_S_HV.png`, `FR_S3_Ku_HH.png`, `FR_S3_Ku_VV.png`, `FR_S3_Ku_HV.png`.
