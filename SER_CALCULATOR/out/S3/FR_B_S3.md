# S3 -- FR_B: edge (fringe) correction added to S2

SER_CALCULATOR 0.7.0; 2026-11-30 23:59; method keller_minus_po; symmetries used: mirror x -> -x (YZ plane), mirror z -> -z (XY plane), mirror x <-> z (diagonal plane), rotation 180 deg about Y, rotation 90 deg about Y; GPU (NVIDIA Warp); total 0.57 min.

## Edges

Sharp convex edges (normals >= 30.0 deg apart): 26599 (200.8 m); open-sheet edges: 3874 (18.2 m). Left out: concave 25025, cracks 24, edges of more than two faces 0.

| Band | Piece length max (mm) | Pieces | Visible pieces per direction (mean) | Time (s) | Double diffraction: pairs | pairs used per direction (mean) | time (s) |
|---|---|---|---|---|---|---|---|
| S | 204.6 | 30473 | 9602 | 4.9 | 440924 | 1527 | 3.2 |
| Ku | 41.4 | 30545 | 9624 | 4.9 | 477874 | 9193 | 5.7 |

## RCS at the band centre, S2 vs S3 (dBsm; median = solid-angle weighted; edges alone = their own RCS)

| Band | Pol | Median S2 | Median S3 | 5 % quantile S2 | 5 % quantile S3 | Min S2 | Min S3 | Max S3 | Median edges alone | Median double diffraction alone |
|---|---|---|---|---|---|---|---|---|---|---|
| S | HH | -7.2 | -5.5 | -18.3 | -16.8 | -40.0 | -53.6 | 14.8 | -11.0 | -56.5 |
| S | VV | -7.6 | -5.6 | -18.6 | -17.1 | -50.1 | -57.2 | 16.0 | -10.2 | -58.9 |
| S | HV | -20.7 | -14.4 | -36.1 | -29.6 | -103.2 | -72.7 | 3.1 | -14.9 | -60.3 |
| Ku | HH | -6.2 | -6.0 | -17.7 | -17.6 | -49.1 | -41.1 | 18.3 | -21.3 | -45.6 |
| Ku | VV | -6.1 | -6.0 | -17.6 | -17.5 | -45.7 | -45.5 | 17.4 | -20.2 | -48.0 |
| Ku | HV | -17.5 | -17.0 | -32.1 | -30.9 | -64.6 | -66.9 | 4.3 | -25.1 | -51.1 |

Maps: `FR_B_S3_S_HH.png`, `FR_B_S3_S_VV.png`, `FR_B_S3_S_HV.png`, `FR_B_S3_Ku_HH.png`, `FR_B_S3_Ku_VV.png`, `FR_B_S3_Ku_HV.png`.
