# S3 -- FR: edge (fringe) correction added to S2

SER_CALCULATOR 0.8.0; 2026-12-03 16:14; method keller_minus_po; symmetries used: mirror el -> -el (plane nose / az 90), mirror az -> -az (plane nose / el 90), mirror az 90 <-> el 90 (diagonal plane), rotation 180 deg about the nose, rotation 90 deg about the nose; materials (models/<model>.materials.json): carbon_carbon 0.4372 m², generic_metal 0.01091 m², gfrp 0.4196 m², gold_canopy 0.0009403 m², ir_mirror 0.04579 m², ram_generic 1.176 m²; narrow-peak directions (ser/peaks.py): 0 edge circles (0 directions), per band Ku 0 (0 facet zones); GPU (NVIDIA Warp); total 21.85 min; bands computed in this run: Ku.

## Edges

Sharp convex edges (normals >= 30.0 deg apart): 26443 (158.8 m); open-sheet edges: 4002 (18.2 m). Left out: concave 23699, cracks 24, edges of more than two faces 0.

| Band | Piece length max (mm) | Pieces | Visible pieces per direction (mean) | Time (s) | Double diffraction: pairs | pairs used per direction (mean) | time (s) |
|---|---|---|---|---|---|---|---|
| Ku | 33.3 | 30609 | 10028 | 139.4 | 526368 | 15504 | 1021.0 |

## Edges by material (fringe terms of a perfect conductor times w = (rho_a + rho_b) / 2, rho = -(gamma_TE + gamma_TM) / 2 at normal incidence; first-order approximation)

| Band | Faces | Length (m) | w at the band center | |w|^2 (dB) |
|---|---|---|---|---|
| Ku | carbon_carbon (open sheet edge); carbon_carbon / carbon_carbon | 11.288 | +0.991 -0.009j | -0.08 |
| Ku | carbon_carbon / generic_metal | 1.497 | +0.995 -0.005j | -0.04 |
| Ku | generic_metal / generic_metal; ir_mirror / ir_mirror | 1.036 | +0.999 +0.000j | -0.01 |
| Ku | generic_metal / gfrp; gfrp / ir_mirror | 4.906 | +0.680 -0.002j | -3.35 |
| Ku | generic_metal / ram_generic | 0.126 | +0.630 +0.094j | -3.92 |
| Ku | gfrp (open sheet edge); gfrp / gfrp | 79.481 | +0.359 -0.003j | -8.89 |
| Ku | gfrp / ram_generic | 1.582 | +0.310 +0.092j | -9.82 |
| Ku | gold_canopy (open sheet edge) | 0.212 | +0.950 +0.000j | -0.45 |
| Ku | ram_generic (open sheet edge); ram_generic / ram_generic | 76.850 | +0.260 +0.187j | -9.88 |

## RCS at the band center, S2 vs S3 (dBsm; median = solid-angle weighted; edges alone = their own RCS)

| Band | Pol | Median S2 | Median S3 | 5 % quantile S2 | 5 % quantile S3 | Min S2 | Min S3 | Max S3 | Median edges alone | Median double diffraction alone |
|---|---|---|---|---|---|---|---|---|---|---|
| Ku | HH | -11.9 | -11.8 | -23.9 | -23.7 | -61.9 | -63.8 | 7.2 | -29.0 | -55.2 |
| Ku | VV | -11.9 | -11.7 | -23.7 | -23.5 | -63.1 | -58.7 | 7.5 | -28.1 | -57.2 |
| Ku | HV | -27.9 | -26.4 | -42.0 | -40.4 | -85.5 | -81.2 | 4.7 | -33.4 | -60.5 |

## RCS against frequency, S3 (dBsm over the az / el grid, solid-angle weighted: mean of the power, median)

| Band | f (GHz) | Mean HH | Mean VV | Mean HV | Median HH | Median VV | Median HV |
|---|---|---|---|---|---|---|---|
| Ku | 12.273 | -9.3 | -9.1 | -17.5 | -12.2 | -12.0 | -26.6 |
| Ku | 12.818 | -9.2 | -8.9 | -17.5 | -12.1 | -11.9 | -26.5 |
| Ku | 13.364 | -8.9 | -8.7 | -17.4 | -11.7 | -11.4 | -26.5 |
| Ku | 13.909 | -8.7 | -8.6 | -17.3 | -11.4 | -11.2 | -26.5 |
| Ku | 14.455 | -8.7 | -8.6 | -17.1 | -11.8 | -11.7 | -26.4 |
| Ku | 15.000 | -8.6 | -8.6 | -16.9 | -11.8 | -11.7 | -26.4 |
| Ku | 15.545 | -8.5 | -8.4 | -16.6 | -12.0 | -11.7 | -26.2 |
| Ku | 16.091 | -8.4 | -8.1 | -16.5 | -11.6 | -11.3 | -26.2 |
| Ku | 16.636 | -8.1 | -7.9 | -16.3 | -11.3 | -10.9 | -25.8 |
| Ku | 17.182 | -8.0 | -7.8 | -16.2 | -11.3 | -11.0 | -25.6 |
| Ku | 17.727 | -7.7 | -7.6 | -16.1 | -11.0 | -10.8 | -25.3 |

Maps: `FR_S3_Ku_HH.png`, `FR_S3_Ku_VV.png`, `FR_S3_Ku_HV.png`.
