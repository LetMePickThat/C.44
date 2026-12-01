# S3 -- FR: edge (fringe) correction added to S2

SER_CALCULATOR 0.7.0; 2026-12-02 00:38; method keller_minus_po; symmetries used: mirror el -> -el (plane nose / az 90), mirror az -> -az (plane nose / el 90), mirror az 90 <-> el 90 (diagonal plane), rotation 180 deg about the nose, rotation 90 deg about the nose; materials (models/<model>.materials.json): aluminium 2.044 m², ir_mirror 0.04579 m² (the edge fringe terms stay those of a perfect conductor until step M4); GPU (NVIDIA Warp); total 0.67 min; bands computed in this run: S, Ku.

## Edges

Sharp convex edges (normals >= 30.0 deg apart): 20948 (153.6 m); open-sheet edges: 3874 (18.2 m). Left out: concave 20956, cracks 24, edges of more than two faces 0.

| Band | Piece length max (mm) | Pieces | Visible pieces per direction (mean) | Time (s) | Double diffraction: pairs | pairs used per direction (mean) | time (s) |
|---|---|---|---|---|---|---|---|
| S | 204.6 | 24822 | 8049 | 4.5 | 418736 | 1593 | 3.3 |
| Ku | 41.4 | 24894 | 8071 | 4.5 | 455176 | 9161 | 5.3 |

## RCS at the band center, S2 vs S3 (dBsm; median = solid-angle weighted; edges alone = their own RCS)

| Band | Pol | Median S2 | Median S3 | 5 % quantile S2 | 5 % quantile S3 | Min S2 | Min S3 | Max S3 | Median edges alone | Median double diffraction alone |
|---|---|---|---|---|---|---|---|---|---|---|
| S | HH | -7.7 | -6.2 | -18.6 | -17.6 | -65.2 | -53.3 | 9.1 | -12.0 | -56.3 |
| S | VV | -8.1 | -6.2 | -19.4 | -17.4 | -44.7 | -46.7 | 11.7 | -11.3 | -58.9 |
| S | HV | -21.3 | -15.1 | -36.7 | -30.0 | -99.7 | -63.0 | 0.7 | -16.2 | -60.0 |
| Ku | HH | -7.0 | -6.9 | -18.7 | -18.7 | -55.9 | -53.4 | 15.9 | -22.1 | -45.8 |
| Ku | VV | -7.0 | -6.8 | -18.5 | -18.3 | -41.7 | -43.8 | 15.9 | -21.2 | -48.3 |
| Ku | HV | -18.2 | -17.7 | -32.1 | -31.4 | -86.2 | -64.0 | 4.6 | -26.1 | -51.5 |

Maps: `FR_S3_S_HH.png`, `FR_S3_S_VV.png`, `FR_S3_S_HV.png`, `FR_S3_Ku_HH.png`, `FR_S3_Ku_VV.png`, `FR_S3_Ku_HV.png`.
