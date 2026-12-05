# S3 -- FR_B: edge (fringe) correction added to S2

SER_CALCULATOR 0.8.0; 2026-12-05 04:10; method keller_minus_po; symmetries used: mirror el -> -el (plane nose / az 90), mirror az -> -az (plane nose / el 90), mirror az 90 <-> el 90 (diagonal plane), rotation 180 deg about the nose, rotation 90 deg about the nose; materials (models/<model>.materials.json): c_sic 0.1419 m², carbon_carbon 0.4372 m², cfrp 0.1263 m², generic_metal 0.08055 m², gfrp 0.4631 m², gold_canopy 0.0009402 m², ir_mirror 0.04579 m², ram_generic 2.388 m²; narrow-peak directions (ser/peaks.py): 0 edge circles (0 directions), per band S 0 (0 facet zones), C 0 (0 facet zones), X 0 (0 facet zones), Ku 0 (0 facet zones); GPU (NVIDIA Warp); total 86.23 min; bands computed in this run: S, C, X, Ku.

## Edges

Sharp convex edges (normals >= 30.0 deg apart): 33913 (206.3 m); open-sheet edges: 4002 (18.2 m). Left out: concave 28505, cracks 24, edges of more than two faces 0.

| Band | Piece length max (mm) | Pieces | Visible pieces per direction (mean) | Time (s) | Double diffraction: pairs | pairs used per direction (mean) | time (s) |
|---|---|---|---|---|---|---|---|
| S | 149.9 | 37915 | 12583 | 135.0 | 465140 | 3023 | 693.1 |
| C | 74.9 | 37947 | 12594 | 135.7 | 472780 | 5131 | 882.4 |
| X | 50.0 | 37979 | 12604 | 142.7 | 486538 | 7362 | 1107.7 |
| Ku | 33.3 | 38079 | 12616 | 142.9 | 551428 | 15650 | 1435.9 |

## Edges by material (fringe terms of a perfect conductor times w = (q_a + q_b) / 2, q = rho^p, rho = -(gamma_TE + gamma_TM) / 2 at normal incidence, p = 2 for the transparent types, 1 for the others (physics.edge_rho_power); first-order approximation)

| Band | Faces | Length (m) | w at the band center | |w|^2 (dB) |
|---|---|---|---|---|
| S | c_sic / c_sic | 0.789 | +0.992 -0.008j | -0.07 |
| S | carbon_carbon (open sheet edge); carbon_carbon / carbon_carbon; cfrp / cfrp | 15.801 | +0.996 -0.004j | -0.03 |
| S | carbon_carbon / generic_metal; cfrp / generic_metal | 2.994 | +0.998 -0.002j | -0.02 |
| S | cfrp / ram_generic | 4.452 | +0.666 -0.082j | -3.47 |
| S | generic_metal / generic_metal | 0.263 | +1.000 +0.000j | +0.00 |
| S | generic_metal / gfrp | 7.273 | +0.483 +0.015j | -6.31 |
| S | generic_metal / ram_generic | 0.650 | +0.667 -0.080j | -3.45 |
| S | gfrp (open sheet edge); gfrp / gfrp | 85.425 | -0.034 +0.030j | -26.97 |
| S | gfrp / ir_mirror | 0.262 | +0.480 +0.015j | -6.36 |
| S | gfrp / ram_generic | 2.640 | +0.150 -0.065j | -15.70 |
| S | gold_canopy (open sheet edge) | 0.212 | +0.902 +0.000j | -0.90 |
| S | ir_mirror / ir_mirror | 0.915 | +0.995 +0.000j | -0.05 |
| S | ram_generic (open sheet edge); ram_generic / ram_generic | 102.854 | +0.335 -0.160j | -8.61 |
| C | c_sic / c_sic | 0.789 | +0.988 -0.011j | -0.10 |
| C | carbon_carbon (open sheet edge); carbon_carbon / carbon_carbon; cfrp / cfrp | 15.801 | +0.994 -0.006j | -0.05 |
| C | carbon_carbon / generic_metal; cfrp / generic_metal | 2.994 | +0.997 -0.003j | -0.02 |
| C | cfrp / ram_generic | 4.452 | +0.637 -0.043j | -3.90 |
| C | generic_metal / generic_metal | 0.263 | +1.000 +0.000j | +0.00 |
| C | generic_metal / gfrp | 7.273 | +0.483 +0.072j | -6.22 |
| C | generic_metal / ram_generic | 0.650 | +0.639 -0.040j | -3.87 |
| C | gfrp (open sheet edge); gfrp / gfrp | 85.425 | -0.034 +0.144j | -16.61 |
| C | gfrp / ir_mirror | 0.262 | +0.480 +0.072j | -6.27 |
| C | gfrp / ram_generic | 2.640 | +0.123 +0.032j | -17.95 |
| C | gold_canopy (open sheet edge) | 0.212 | +0.902 +0.000j | -0.90 |
| C | ir_mirror / ir_mirror | 0.915 | +0.995 +0.000j | -0.05 |
| C | ram_generic (open sheet edge); ram_generic / ram_generic | 102.854 | +0.279 -0.080j | -10.74 |
| X | c_sic / c_sic | 0.789 | +0.985 -0.015j | -0.13 |
| X | carbon_carbon (open sheet edge); carbon_carbon / carbon_carbon | 11.288 | +0.993 -0.007j | -0.06 |
| X | carbon_carbon / generic_metal; cfrp / generic_metal | 2.994 | +0.997 -0.003j | -0.03 |
| X | cfrp / cfrp | 4.513 | +0.994 -0.006j | -0.05 |
| X | cfrp / ram_generic | 4.452 | +0.610 +0.005j | -4.30 |
| X | generic_metal / generic_metal | 0.263 | +1.000 +0.000j | +0.00 |
| X | generic_metal / gfrp | 7.273 | +0.566 +0.127j | -4.73 |
| X | generic_metal / ram_generic | 0.650 | +0.613 +0.008j | -4.25 |
| X | gfrp (open sheet edge); gfrp / gfrp | 85.425 | +0.132 +0.254j | -10.87 |
| X | gfrp / ir_mirror | 0.262 | +0.563 +0.127j | -4.77 |
| X | gfrp / ram_generic | 2.640 | +0.179 +0.135j | -13.00 |
| X | gold_canopy (open sheet edge) | 0.212 | +0.902 +0.000j | -0.90 |
| X | ir_mirror / ir_mirror | 0.915 | +0.995 +0.000j | -0.05 |
| X | ram_generic (open sheet edge); ram_generic / ram_generic | 102.854 | +0.226 +0.016j | -12.91 |
| Ku | c_sic / c_sic | 0.789 | +0.982 -0.018j | -0.16 |
| Ku | carbon_carbon (open sheet edge); carbon_carbon / carbon_carbon | 11.288 | +0.991 -0.009j | -0.08 |
| Ku | carbon_carbon / generic_metal; cfrp / generic_metal | 2.994 | +0.996 -0.004j | -0.04 |
| Ku | cfrp / cfrp | 4.513 | +0.993 -0.007j | -0.06 |
| Ku | cfrp / ram_generic | 4.452 | +0.626 +0.090j | -3.98 |
| Ku | generic_metal / generic_metal | 0.263 | +1.000 +0.000j | +0.00 |
| Ku | generic_metal / gfrp | 7.273 | +0.681 +0.066j | -3.30 |
| Ku | generic_metal / ram_generic | 0.650 | +0.630 +0.094j | -3.92 |
| Ku | gfrp (open sheet edge); gfrp / gfrp | 85.425 | +0.361 +0.132j | -8.30 |
| Ku | gfrp / ir_mirror | 0.262 | +0.678 +0.066j | -3.34 |
| Ku | gfrp / ram_generic | 2.640 | +0.311 +0.160j | -9.14 |
| Ku | gold_canopy (open sheet edge) | 0.212 | +0.902 +0.000j | -0.90 |
| Ku | ir_mirror / ir_mirror | 0.915 | +0.995 +0.000j | -0.05 |
| Ku | ram_generic (open sheet edge); ram_generic / ram_generic | 102.854 | +0.260 +0.187j | -9.88 |

## RCS at the band center, S2 vs S3 (dBsm; median = solid-angle weighted; edges alone = their own RCS)

| Band | Pol | Median S2 | Median S3 | 5 % quantile S2 | 5 % quantile S3 | Min S2 | Min S3 | Max S3 | Median edges alone | Median double diffraction alone |
|---|---|---|---|---|---|---|---|---|---|---|
| S | HH | -11.4 | -11.0 | -23.2 | -22.8 | -62.0 | -66.2 | 7.0 | -21.8 | -68.8 |
| S | VV | -11.1 | -10.5 | -23.0 | -22.1 | -67.8 | -69.4 | 7.0 | -20.5 | -72.0 |
| S | HV | -26.5 | -22.3 | -39.8 | -36.9 | -89.5 | -84.0 | -5.2 | -25.2 | -77.0 |
| C | HH | -11.1 | -11.0 | -22.9 | -22.6 | -59.7 | -57.2 | 7.1 | -26.1 | -69.6 |
| C | VV | -11.1 | -10.9 | -22.9 | -22.7 | -60.7 | -60.2 | 7.3 | -24.7 | -71.1 |
| C | HV | -25.7 | -24.3 | -39.2 | -37.7 | -75.3 | -72.1 | 3.1 | -29.5 | -70.3 |
| X | HH | -10.6 | -10.5 | -22.6 | -22.5 | -68.5 | -65.3 | 8.6 | -27.6 | -60.0 |
| X | VV | -10.8 | -10.5 | -22.7 | -22.4 | -60.5 | -64.3 | 8.5 | -26.5 | -61.1 |
| X | HV | -26.1 | -24.5 | -39.3 | -37.7 | -85.6 | -91.6 | 0.6 | -30.7 | -65.5 |
| Ku | HH | -10.6 | -10.6 | -22.4 | -22.4 | -57.3 | -63.1 | 11.3 | -28.3 | -54.6 |
| Ku | VV | -10.6 | -10.6 | -22.4 | -22.4 | -64.0 | -64.8 | 11.2 | -27.1 | -56.8 |
| Ku | HV | -25.3 | -24.2 | -38.4 | -37.6 | -89.3 | -79.1 | 4.8 | -32.5 | -59.9 |

## RCS against frequency, S3 (dBsm over the az / el grid, solid-angle weighted: mean of the power, median)

| Band | f (GHz) | Mean HH | Mean VV | Mean HV | Median HH | Median VV | Median HV |
|---|---|---|---|---|---|---|---|
| S | 2.091 | -7.3 | -6.6 | -16.4 | -10.1 | -9.9 | -21.0 |
| S | 2.273 | -7.3 | -7.0 | -16.4 | -10.6 | -9.9 | -20.8 |
| S | 2.455 | -7.7 | -7.1 | -16.5 | -11.0 | -10.3 | -20.8 |
| S | 2.636 | -7.9 | -7.0 | -16.9 | -11.0 | -10.5 | -21.8 |
| S | 2.818 | -8.0 | -7.2 | -17.1 | -11.1 | -10.4 | -22.1 |
| S | 3.000 | -8.0 | -7.5 | -17.3 | -11.0 | -10.5 | -22.3 |
| S | 3.182 | -7.8 | -7.2 | -17.2 | -10.8 | -10.3 | -22.4 |
| S | 3.364 | -7.9 | -7.4 | -17.1 | -10.7 | -10.1 | -22.4 |
| S | 3.545 | -8.1 | -7.6 | -17.3 | -10.6 | -10.2 | -22.5 |
| S | 3.727 | -8.3 | -7.8 | -17.8 | -10.7 | -10.4 | -22.7 |
| S | 3.909 | -8.2 | -7.7 | -17.9 | -10.7 | -10.5 | -23.0 |
| C | 4.182 | -8.2 | -8.3 | -17.9 | -10.9 | -10.8 | -23.3 |
| C | 4.545 | -8.2 | -8.1 | -18.0 | -11.1 | -11.1 | -23.7 |
| C | 4.909 | -8.3 | -8.1 | -18.2 | -11.0 | -10.9 | -23.9 |
| C | 5.273 | -8.3 | -7.9 | -18.0 | -11.2 | -11.1 | -23.8 |
| C | 5.636 | -8.2 | -8.0 | -17.8 | -10.8 | -10.8 | -23.8 |
| C | 6.000 | -8.3 | -8.1 | -18.1 | -11.0 | -10.9 | -24.3 |
| C | 6.364 | -8.3 | -8.3 | -18.1 | -10.9 | -11.0 | -24.2 |
| C | 6.727 | -8.3 | -8.3 | -18.0 | -10.7 | -10.8 | -24.1 |
| C | 7.091 | -8.2 | -8.1 | -17.9 | -10.8 | -10.8 | -24.1 |
| C | 7.455 | -8.1 | -7.9 | -17.7 | -11.0 | -11.0 | -24.0 |
| C | 7.818 | -8.2 | -8.0 | -17.5 | -11.2 | -11.1 | -23.9 |
| X | 8.182 | -8.4 | -8.1 | -17.5 | -11.4 | -11.0 | -24.2 |
| X | 8.545 | -8.6 | -8.3 | -17.4 | -11.3 | -11.0 | -24.4 |
| X | 8.909 | -8.6 | -8.4 | -17.3 | -11.4 | -11.2 | -24.5 |
| X | 9.273 | -8.3 | -8.1 | -17.1 | -11.0 | -11.0 | -24.3 |
| X | 9.636 | -7.9 | -7.8 | -17.1 | -10.7 | -10.6 | -24.4 |
| X | 10.000 | -7.8 | -7.8 | -16.9 | -10.5 | -10.5 | -24.5 |
| X | 10.364 | -7.8 | -7.8 | -16.9 | -10.6 | -10.6 | -24.5 |
| X | 10.727 | -8.1 | -8.1 | -16.8 | -11.2 | -11.1 | -24.7 |
| X | 11.091 | -8.2 | -8.0 | -16.9 | -10.9 | -10.7 | -24.9 |
| X | 11.455 | -8.2 | -7.9 | -16.9 | -11.0 | -10.8 | -24.8 |
| X | 11.818 | -8.0 | -7.6 | -16.8 | -11.1 | -10.9 | -24.8 |
| Ku | 12.273 | -8.0 | -7.6 | -16.9 | -11.2 | -11.0 | -24.9 |
| Ku | 12.818 | -8.0 | -7.7 | -16.8 | -11.2 | -11.0 | -24.7 |
| Ku | 13.364 | -7.5 | -7.4 | -16.6 | -10.8 | -10.6 | -24.5 |
| Ku | 13.909 | -7.1 | -7.0 | -16.6 | -10.4 | -10.2 | -24.5 |
| Ku | 14.455 | -7.1 | -7.0 | -16.4 | -10.5 | -10.5 | -24.3 |
| Ku | 15.000 | -7.0 | -7.0 | -16.2 | -10.6 | -10.6 | -24.2 |
| Ku | 15.545 | -6.6 | -6.6 | -15.9 | -10.8 | -10.6 | -24.1 |
| Ku | 16.091 | -6.3 | -6.2 | -15.8 | -10.3 | -10.1 | -24.0 |
| Ku | 16.636 | -6.3 | -6.1 | -15.6 | -9.9 | -9.6 | -23.7 |
| Ku | 17.182 | -6.0 | -6.0 | -15.4 | -9.8 | -9.6 | -23.5 |
| Ku | 17.727 | -5.6 | -5.6 | -15.4 | -9.7 | -9.5 | -23.3 |

Maps: `FR_B_S3_S_HH.png`, `FR_B_S3_S_VV.png`, `FR_B_S3_S_HV.png`, `FR_B_S3_C_HH.png`, `FR_B_S3_C_VV.png`, `FR_B_S3_C_HV.png`, `FR_B_S3_X_HH.png`, `FR_B_S3_X_VV.png`, `FR_B_S3_X_HV.png`, `FR_B_S3_Ku_HH.png`, `FR_B_S3_Ku_VV.png`, `FR_B_S3_Ku_HV.png`.
