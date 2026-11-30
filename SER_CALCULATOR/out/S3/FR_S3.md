# S3 -- FR: edge (fringe) correction added to S2

SER_CALCULATOR 0.7.0; 2026-11-30 23:57; method keller_minus_po; symmetries used: mirror x -> -x (YZ plane), mirror z -> -z (XY plane), mirror x <-> z (diagonal plane), rotation 180 deg about Y, rotation 90 deg about Y; GPU (NVIDIA Warp); total 0.50 min.

## Edges

Sharp convex edges (normals >= 30.0 deg apart): 20948 (153.6 m); open-sheet edges: 3874 (18.2 m). Left out: concave 20956, cracks 24, edges of more than two faces 0.

| Band | Piece length max (mm) | Pieces | Visible pieces per direction (mean) | Time (s) | Double diffraction: pairs | pairs used per direction (mean) | time (s) |
|---|---|---|---|---|---|---|---|
| S | 204.6 | 24822 | 7872 | 3.8 | 418736 | 1583 | 2.8 |
| Ku | 41.4 | 24894 | 7894 | 3.8 | 455176 | 9062 | 4.4 |

## RCS at the band centre, S2 vs S3 (dBsm; median = solid-angle weighted; edges alone = their own RCS)

| Band | Pol | Median S2 | Median S3 | 5 % quantile S2 | 5 % quantile S3 | Min S2 | Min S3 | Max S3 | Median edges alone | Median double diffraction alone |
|---|---|---|---|---|---|---|---|---|---|---|
| S | HH | -7.6 | -6.2 | -18.8 | -17.4 | -44.9 | -51.5 | 9.1 | -12.0 | -56.3 |
| S | VV | -8.1 | -6.2 | -19.3 | -17.3 | -54.8 | -42.6 | 11.7 | -11.3 | -58.9 |
| S | HV | -21.3 | -15.2 | -36.4 | -30.0 | -103.2 | -65.0 | 0.8 | -16.2 | -60.0 |
| Ku | HH | -7.0 | -7.0 | -18.4 | -18.7 | -49.2 | -50.1 | 15.9 | -22.1 | -45.8 |
| Ku | VV | -6.9 | -6.8 | -18.5 | -18.4 | -43.6 | -46.1 | 15.9 | -21.2 | -48.3 |
| Ku | HV | -18.2 | -17.7 | -32.1 | -31.5 | -84.0 | -66.6 | 4.8 | -26.1 | -51.5 |

Maps: `FR_S3_S_HH.png`, `FR_S3_S_VV.png`, `FR_S3_S_HV.png`, `FR_S3_Ku_HH.png`, `FR_S3_Ku_VV.png`, `FR_S3_Ku_HV.png`.
