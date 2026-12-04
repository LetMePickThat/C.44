# S3 -- FR: edge (fringe) correction added to S2

SER_CALCULATOR 0.8.0; 2026-12-04 03:02; method keller_minus_po; symmetries used: mirror el -> -el (plane nose / az 90), mirror az -> -az (plane nose / el 90), mirror az 90 <-> el 90 (diagonal plane), rotation 180 deg about the nose, rotation 90 deg about the nose; materials (models/<model>.materials.json): c_sic 0.1419 m², carbon_carbon 0.2953 m², cfrp 0.0467 m², generic_metal 0.01062 m², gfrp 0.4199 m², gold_canopy 0.0009403 m², ir_mirror 0.04579 m², ram_generic 1.13 m²; narrow-peak directions (ser/peaks.py): 0 edge circles (0 directions), per band S 0 (0 facet zones), C 0 (0 facet zones), X 0 (0 facet zones), Ku 0 (0 facet zones); GPU (NVIDIA Warp); total 70.15 min; bands computed in this run: S, C, X, Ku.

## Edges

Sharp convex edges (normals >= 30.0 deg apart): 26443 (158.8 m); open-sheet edges: 4002 (18.2 m). Left out: concave 23699, cracks 24, edges of more than two faces 0.

| Band | Piece length max (mm) | Pieces | Visible pieces per direction (mean) | Time (s) | Double diffraction: pairs | pairs used per direction (mean) | time (s) |
|---|---|---|---|---|---|---|---|
| S | 149.9 | 30445 | 9994 | 116.9 | 442602 | 3079 | 581.7 |
| C | 74.9 | 30477 | 10005 | 117.0 | 450122 | 5168 | 713.5 |
| X | 50.0 | 30509 | 10015 | 117.1 | 463530 | 7344 | 866.4 |
| Ku | 33.3 | 30609 | 10028 | 117.4 | 526368 | 15504 | 1082.0 |

## Edges by material (fringe terms of a perfect conductor times w = (q_a + q_b) / 2, q = rho^p, rho = -(gamma_TE + gamma_TM) / 2 at normal incidence, p = 2 for the transparent types, 1 for the others (physics.edge_rho_power); first-order approximation)

| Band | Faces | Length (m) | w at the band center | |w|^2 (dB) |
|---|---|---|---|---|
| S | c_sic / c_sic | 0.789 | +0.992 -0.008j | -0.07 |
| S | carbon_carbon (open sheet edge); carbon_carbon / carbon_carbon | 10.499 | +0.996 -0.004j | -0.04 |
| S | carbon_carbon / generic_metal | 1.497 | +0.998 -0.002j | -0.02 |
| S | cfrp / ram_generic | 0.859 | +0.666 -0.082j | -3.47 |
| S | generic_metal / gfrp | 4.765 | +0.483 +0.015j | -6.31 |
| S | generic_metal / ram_generic | 0.126 | +0.667 -0.080j | -3.45 |
| S | gfrp (open sheet edge); gfrp / gfrp | 79.481 | -0.034 +0.030j | -26.97 |
| S | gfrp / ir_mirror | 0.262 | +0.480 +0.015j | -6.36 |
| S | gfrp / ram_generic | 1.582 | +0.150 -0.065j | -15.70 |
| S | gold_canopy (open sheet edge) | 0.212 | +0.902 +0.000j | -0.90 |
| S | ir_mirror / ir_mirror | 0.915 | +0.995 +0.000j | -0.05 |
| S | ram_generic (open sheet edge); ram_generic / ram_generic | 75.991 | +0.335 -0.160j | -8.61 |
| C | c_sic / c_sic | 0.789 | +0.988 -0.011j | -0.10 |
| C | carbon_carbon (open sheet edge); carbon_carbon / carbon_carbon | 10.499 | +0.994 -0.006j | -0.05 |
| C | carbon_carbon / generic_metal | 1.497 | +0.997 -0.003j | -0.03 |
| C | cfrp / ram_generic | 0.859 | +0.637 -0.043j | -3.90 |
| C | generic_metal / gfrp | 4.765 | +0.483 +0.072j | -6.22 |
| C | generic_metal / ram_generic | 0.126 | +0.639 -0.040j | -3.87 |
| C | gfrp (open sheet edge); gfrp / gfrp | 79.481 | -0.034 +0.144j | -16.61 |
| C | gfrp / ir_mirror | 0.262 | +0.480 +0.072j | -6.27 |
| C | gfrp / ram_generic | 1.582 | +0.123 +0.032j | -17.95 |
| C | gold_canopy (open sheet edge) | 0.212 | +0.902 +0.000j | -0.90 |
| C | ir_mirror / ir_mirror | 0.915 | +0.995 +0.000j | -0.05 |
| C | ram_generic (open sheet edge); ram_generic / ram_generic | 75.991 | +0.279 -0.080j | -10.74 |
| X | c_sic / c_sic | 0.789 | +0.985 -0.015j | -0.13 |
| X | carbon_carbon (open sheet edge); carbon_carbon / carbon_carbon | 10.499 | +0.993 -0.007j | -0.06 |
| X | carbon_carbon / generic_metal | 1.497 | +0.996 -0.004j | -0.03 |
| X | cfrp / ram_generic | 0.859 | +0.610 +0.005j | -4.30 |
| X | generic_metal / gfrp | 4.765 | +0.566 +0.127j | -4.73 |
| X | generic_metal / ram_generic | 0.126 | +0.613 +0.008j | -4.25 |
| X | gfrp (open sheet edge); gfrp / gfrp | 79.481 | +0.132 +0.254j | -10.87 |
| X | gfrp / ir_mirror | 0.262 | +0.563 +0.127j | -4.77 |
| X | gfrp / ram_generic | 1.582 | +0.179 +0.135j | -13.00 |
| X | gold_canopy (open sheet edge) | 0.212 | +0.902 +0.000j | -0.90 |
| X | ir_mirror / ir_mirror | 0.915 | +0.995 +0.000j | -0.05 |
| X | ram_generic (open sheet edge); ram_generic / ram_generic | 75.991 | +0.226 +0.016j | -12.91 |
| Ku | c_sic / c_sic | 0.789 | +0.982 -0.018j | -0.16 |
| Ku | carbon_carbon (open sheet edge); carbon_carbon / carbon_carbon | 10.499 | +0.991 -0.009j | -0.08 |
| Ku | carbon_carbon / generic_metal | 1.497 | +0.995 -0.005j | -0.04 |
| Ku | cfrp / ram_generic | 0.859 | +0.626 +0.090j | -3.98 |
| Ku | generic_metal / gfrp | 4.765 | +0.681 +0.066j | -3.30 |
| Ku | generic_metal / ram_generic | 0.126 | +0.630 +0.094j | -3.92 |
| Ku | gfrp (open sheet edge); gfrp / gfrp | 79.481 | +0.361 +0.132j | -8.30 |
| Ku | gfrp / ir_mirror | 0.262 | +0.678 +0.066j | -3.34 |
| Ku | gfrp / ram_generic | 1.582 | +0.311 +0.160j | -9.14 |
| Ku | gold_canopy (open sheet edge) | 0.212 | +0.902 +0.000j | -0.90 |
| Ku | ir_mirror / ir_mirror | 0.915 | +0.995 +0.000j | -0.05 |
| Ku | ram_generic (open sheet edge); ram_generic / ram_generic | 75.991 | +0.260 +0.187j | -9.88 |

## RCS at the band center, S2 vs S3 (dBsm; median = solid-angle weighted; edges alone = their own RCS)

| Band | Pol | Median S2 | Median S3 | 5 % quantile S2 | 5 % quantile S3 | Min S2 | Min S3 | Max S3 | Median edges alone | Median double diffraction alone |
|---|---|---|---|---|---|---|---|---|---|---|
| S | HH | -11.6 | -11.2 | -22.5 | -22.6 | -62.8 | -64.5 | 2.6 | -22.4 | -68.7 |
| S | VV | -11.2 | -10.8 | -22.8 | -22.5 | -74.7 | -74.6 | 2.6 | -21.7 | -71.9 |
| S | HV | -26.9 | -22.8 | -40.1 | -37.4 | -84.5 | -95.9 | -5.0 | -25.6 | -76.7 |
| C | HH | -11.4 | -11.3 | -22.9 | -22.6 | -56.1 | -66.5 | 3.3 | -26.8 | -69.7 |
| C | VV | -11.4 | -11.2 | -22.7 | -22.5 | -64.6 | -62.3 | 3.3 | -25.7 | -71.3 |
| C | HV | -25.9 | -24.8 | -39.5 | -38.2 | -78.9 | -90.9 | -4.6 | -30.4 | -70.4 |
| X | HH | -10.8 | -10.7 | -23.1 | -22.9 | -67.8 | -66.1 | 7.2 | -28.1 | -60.3 |
| X | VV | -11.0 | -10.8 | -23.2 | -23.0 | -59.9 | -70.9 | 7.2 | -27.2 | -61.4 |
| X | HV | -26.2 | -24.9 | -39.5 | -38.1 | -84.9 | -91.9 | 0.4 | -31.2 | -65.8 |
| Ku | HH | -11.1 | -11.0 | -22.8 | -22.7 | -62.9 | -70.6 | 8.8 | -28.9 | -55.1 |
| Ku | VV | -11.1 | -11.0 | -22.8 | -22.7 | -83.7 | -65.8 | 8.9 | -27.9 | -57.0 |
| Ku | HV | -25.5 | -24.6 | -38.6 | -37.8 | -93.2 | -79.6 | 4.6 | -33.3 | -60.3 |

## RCS against frequency, S3 (dBsm over the az / el grid, solid-angle weighted: mean of the power, median)

| Band | f (GHz) | Mean HH | Mean VV | Mean HV | Median HH | Median VV | Median HV |
|---|---|---|---|---|---|---|---|
| S | 2.091 | -8.5 | -7.9 | -16.9 | -10.3 | -10.3 | -21.4 |
| S | 2.273 | -8.8 | -8.3 | -17.4 | -11.1 | -10.6 | -21.2 |
| S | 2.455 | -9.1 | -8.3 | -17.6 | -11.3 | -10.6 | -21.6 |
| S | 2.636 | -9.1 | -8.2 | -17.8 | -11.2 | -10.7 | -22.3 |
| S | 2.818 | -9.2 | -8.3 | -17.8 | -11.3 | -10.8 | -22.5 |
| S | 3.000 | -9.1 | -8.7 | -17.8 | -11.2 | -10.8 | -22.8 |
| S | 3.182 | -8.9 | -8.3 | -17.5 | -11.0 | -10.7 | -22.9 |
| S | 3.364 | -9.0 | -8.4 | -17.5 | -10.9 | -10.2 | -23.1 |
| S | 3.545 | -9.2 | -8.7 | -17.9 | -11.0 | -10.5 | -23.2 |
| S | 3.727 | -9.3 | -8.9 | -18.3 | -11.0 | -10.6 | -23.3 |
| S | 3.909 | -9.1 | -8.7 | -18.4 | -11.0 | -10.8 | -23.4 |
| C | 4.182 | -9.1 | -9.3 | -18.2 | -11.1 | -11.2 | -23.8 |
| C | 4.545 | -9.1 | -9.1 | -18.3 | -11.5 | -11.4 | -24.1 |
| C | 4.909 | -9.1 | -9.0 | -18.4 | -11.2 | -11.1 | -24.3 |
| C | 5.273 | -9.0 | -8.8 | -18.1 | -11.4 | -11.4 | -24.1 |
| C | 5.636 | -9.0 | -8.9 | -18.0 | -11.1 | -11.1 | -24.2 |
| C | 6.000 | -9.0 | -8.9 | -18.5 | -11.3 | -11.2 | -24.8 |
| C | 6.364 | -9.1 | -9.2 | -18.3 | -11.3 | -11.4 | -24.6 |
| C | 6.727 | -9.1 | -9.1 | -18.2 | -11.0 | -11.2 | -24.5 |
| C | 7.091 | -8.8 | -8.9 | -18.1 | -11.0 | -11.1 | -24.5 |
| C | 7.455 | -8.6 | -8.6 | -17.8 | -11.2 | -11.3 | -24.4 |
| C | 7.818 | -8.7 | -8.6 | -17.6 | -11.4 | -11.2 | -24.3 |
| X | 8.182 | -9.0 | -8.8 | -17.5 | -11.6 | -11.3 | -24.6 |
| X | 8.545 | -9.2 | -9.0 | -17.6 | -11.5 | -11.2 | -24.7 |
| X | 8.909 | -9.2 | -9.0 | -17.4 | -11.7 | -11.5 | -24.8 |
| X | 9.273 | -8.9 | -8.7 | -17.2 | -11.3 | -11.2 | -24.6 |
| X | 9.636 | -8.4 | -8.3 | -17.1 | -10.9 | -11.0 | -24.7 |
| X | 10.000 | -8.2 | -8.2 | -17.0 | -10.7 | -10.8 | -24.9 |
| X | 10.364 | -8.2 | -8.3 | -17.0 | -10.8 | -10.9 | -24.8 |
| X | 10.727 | -8.6 | -8.7 | -17.0 | -11.5 | -11.4 | -25.0 |
| X | 11.091 | -8.7 | -8.6 | -17.0 | -11.3 | -11.1 | -25.2 |
| X | 11.455 | -8.7 | -8.4 | -17.0 | -11.3 | -11.1 | -25.0 |
| X | 11.818 | -8.5 | -8.2 | -17.0 | -11.5 | -11.3 | -25.0 |
| Ku | 12.273 | -8.5 | -8.2 | -17.0 | -11.5 | -11.4 | -25.2 |
| Ku | 12.818 | -8.5 | -8.3 | -16.9 | -11.5 | -11.4 | -25.0 |
| Ku | 13.364 | -8.0 | -8.0 | -16.8 | -11.0 | -10.9 | -24.8 |
| Ku | 13.909 | -7.7 | -7.7 | -16.8 | -10.8 | -10.7 | -24.8 |
| Ku | 14.455 | -7.8 | -7.7 | -16.5 | -10.9 | -10.9 | -24.7 |
| Ku | 15.000 | -7.8 | -7.8 | -16.3 | -11.0 | -11.0 | -24.6 |
| Ku | 15.545 | -7.4 | -7.4 | -16.0 | -11.2 | -11.0 | -24.3 |
| Ku | 16.091 | -7.1 | -7.0 | -16.0 | -10.8 | -10.6 | -24.3 |
| Ku | 16.636 | -7.2 | -7.0 | -15.8 | -10.4 | -10.2 | -24.0 |
| Ku | 17.182 | -7.0 | -7.0 | -15.7 | -10.4 | -10.2 | -23.8 |
| Ku | 17.727 | -6.5 | -6.5 | -15.6 | -10.2 | -10.0 | -23.6 |

Maps: `FR_S3_S_HH.png`, `FR_S3_S_VV.png`, `FR_S3_S_HV.png`, `FR_S3_C_HH.png`, `FR_S3_C_VV.png`, `FR_S3_C_HV.png`, `FR_S3_X_HH.png`, `FR_S3_X_VV.png`, `FR_S3_X_HV.png`, `FR_S3_Ku_HH.png`, `FR_S3_Ku_VV.png`, `FR_S3_Ku_HV.png`.
