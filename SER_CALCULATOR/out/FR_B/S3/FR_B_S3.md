# S3 -- FR_B: edge (fringe) correction added to S2

SER_CALCULATOR 0.7.0; 2026-12-02 23:02; method keller_minus_po; symmetries used: mirror el -> -el (plane nose / az 90), mirror az -> -az (plane nose / el 90), mirror az 90 <-> el 90 (diagonal plane), rotation 180 deg about the nose, rotation 90 deg about the nose; materials: perfect conductor everywhere; GPU (NVIDIA Warp); total 0.73 min; bands computed in this run: S, Ku.

## Edges

Sharp convex edges (normals >= 30.0 deg apart): 26599 (200.8 m); open-sheet edges: 3874 (18.2 m). Left out: concave 25025, cracks 24, edges of more than two faces 0.

| Band | Piece length max (mm) | Pieces | Visible pieces per direction (mean) | Time (s) | Double diffraction: pairs | pairs used per direction (mean) | time (s) |
|---|---|---|---|---|---|---|---|
| S | 204.6 | 30473 | 9844 | 5.7 | 440924 | 1537 | 3.8 |
| Ku | 41.4 | 30545 | 9866 | 5.7 | 477874 | 9320 | 6.6 |

## RCS at the band center, S2 vs S3 (dBsm; median = solid-angle weighted; edges alone = their own RCS)

| Band | Pol | Median S2 | Median S3 | 5 % quantile S2 | 5 % quantile S3 | Min S2 | Min S3 | Max S3 | Median edges alone | Median double diffraction alone |
|---|---|---|---|---|---|---|---|---|---|---|
| S | HH | -7.2 | -5.5 | -18.3 | -16.9 | -44.9 | -47.7 | 14.8 | -11.0 | -56.5 |
| S | VV | -7.6 | -5.6 | -18.5 | -17.1 | -49.5 | -42.6 | 16.1 | -10.2 | -58.9 |
| S | HV | -20.6 | -14.5 | -36.4 | -29.6 | -99.7 | -59.8 | 3.1 | -14.9 | -60.3 |
| Ku | HH | -6.2 | -6.0 | -17.7 | -17.5 | -53.4 | -42.0 | 18.4 | -21.3 | -45.6 |
| Ku | VV | -6.1 | -6.0 | -17.5 | -17.5 | -47.4 | -55.1 | 17.4 | -20.2 | -48.0 |
| Ku | HV | -17.6 | -17.0 | -32.0 | -31.0 | -62.5 | -63.0 | 4.3 | -25.1 | -51.1 |

Maps: `FR_B_S3_S_HH.png`, `FR_B_S3_S_VV.png`, `FR_B_S3_S_HV.png`, `FR_B_S3_Ku_HH.png`, `FR_B_S3_Ku_VV.png`, `FR_B_S3_Ku_HV.png`.
