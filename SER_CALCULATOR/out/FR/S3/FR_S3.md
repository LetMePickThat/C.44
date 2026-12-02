# S3 -- FR: edge (fringe) correction added to S2

SER_CALCULATOR 0.7.0; 2026-12-02 10:57; method keller_minus_po; symmetries used: mirror el -> -el (plane nose / az 90), mirror az -> -az (plane nose / el 90), mirror az 90 <-> el 90 (diagonal plane), rotation 180 deg about the nose, rotation 90 deg about the nose; materials (models/<model>.materials.json): aluminium 0.02523 m², cfrp 0.4372 m², gfrp 0.419 m², gold_canopy 0.0009403 m², ir_mirror 0.04579 m², ram_generic 1.162 m²; GPU (NVIDIA Warp); total 2.65 min; bands computed in this run: S, Ku.

## Edges

Sharp convex edges (normals >= 30.0 deg apart): 20948 (153.6 m); open-sheet edges: 3874 (18.2 m). Left out: concave 20956, cracks 24, edges of more than two faces 0.

| Band | Piece length max (mm) | Pieces | Visible pieces per direction (mean) | Time (s) | Double diffraction: pairs | pairs used per direction (mean) | time (s) |
|---|---|---|---|---|---|---|---|
| S | 204.6 | 24822 | 8049 | 10.4 | 418736 | 1593 | 40.2 |
| Ku | 41.4 | 24894 | 8071 | 10.5 | 455176 | 9161 | 71.3 |

## Edges by material (fringe terms of a perfect conductor times w = (rho_a + rho_b) / 2, rho = -(gamma_TE + gamma_TM) / 2 at normal incidence; first-order approximation)

| Band | Faces | Length (m) | w at the band center | |w|^2 (dB) |
|---|---|---|---|---|
| S | aluminium / aluminium; ir_mirror / ir_mirror | 1.893 | +1.000 +0.000j | -0.00 |
| S | aluminium / cfrp | 1.497 | +0.997 -0.003j | -0.02 |
| S | aluminium / gfrp; gfrp / ir_mirror | 4.906 | +0.680 -0.002j | -3.35 |
| S | cfrp (open sheet edge); cfrp / cfrp | 11.288 | +0.994 -0.006j | -0.05 |
| S | gfrp (open sheet edge); gfrp / gfrp | 81.312 | +0.359 -0.003j | -8.89 |
| S | gfrp / ram_generic | 1.652 | +0.351 -0.087j | -8.84 |
| S | gold_canopy (open sheet edge) | 0.212 | +0.950 +0.000j | -0.45 |
| S | ram_generic (open sheet edge); ram_generic / ram_generic | 69.008 | +0.342 -0.171j | -8.35 |
| Ku | aluminium / aluminium; ir_mirror / ir_mirror | 1.893 | +1.000 +0.000j | -0.00 |
| Ku | aluminium / cfrp | 1.497 | +0.994 -0.006j | -0.05 |
| Ku | aluminium / gfrp; gfrp / ir_mirror | 4.906 | +0.680 -0.002j | -3.35 |
| Ku | cfrp (open sheet edge); cfrp / cfrp | 11.288 | +0.988 -0.012j | -0.11 |
| Ku | gfrp (open sheet edge); gfrp / gfrp | 81.312 | +0.359 -0.003j | -8.89 |
| Ku | gfrp / ram_generic | 1.652 | +0.299 +0.075j | -10.21 |
| Ku | gold_canopy (open sheet edge) | 0.212 | +0.950 +0.000j | -0.45 |
| Ku | ram_generic (open sheet edge); ram_generic / ram_generic | 69.008 | +0.239 +0.154j | -10.92 |

## RCS at the band center, S2 vs S3 (dBsm; median = solid-angle weighted; edges alone = their own RCS)

| Band | Pol | Median S2 | Median S3 | 5 % quantile S2 | 5 % quantile S3 | Min S2 | Min S3 | Max S3 | Median edges alone | Median double diffraction alone |
|---|---|---|---|---|---|---|---|---|---|---|
| S | HH | -11.8 | -11.0 | -23.5 | -22.4 | -48.5 | -58.7 | 1.3 | -20.3 | -72.9 |
| S | VV | -11.8 | -10.6 | -23.9 | -21.6 | -54.7 | -52.4 | 3.5 | -19.5 | -75.8 |
| S | HV | -29.8 | -21.6 | -45.5 | -37.3 | -114.3 | -67.8 | -4.4 | -24.4 | -77.0 |
| Ku | HH | -11.6 | -11.4 | -23.5 | -23.3 | -46.1 | -53.1 | 8.0 | -29.0 | -58.9 |
| Ku | VV | -11.4 | -11.3 | -23.3 | -23.2 | -52.6 | -56.0 | 8.0 | -28.0 | -60.3 |
| Ku | HV | -28.2 | -26.5 | -41.8 | -40.1 | -87.6 | -72.2 | 3.7 | -33.0 | -65.1 |

Maps: `FR_S3_S_HH.png`, `FR_S3_S_VV.png`, `FR_S3_S_HV.png`, `FR_S3_Ku_HH.png`, `FR_S3_Ku_VV.png`, `FR_S3_Ku_HV.png`.
