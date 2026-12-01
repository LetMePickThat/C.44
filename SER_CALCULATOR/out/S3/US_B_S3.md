# S3 -- US_B: edge (fringe) correction added to S2

SER_CALCULATOR 0.7.0; 2026-12-01 09:30; method keller_minus_po; symmetries used: mirror x -> -x (YZ plane); GPU (NVIDIA Warp); total 1.74 min.

## Edges

Sharp convex edges (normals >= 30.0 deg apart): 45191 (162.5 m); open-sheet edges: 4851 (19.7 m). Left out: concave 9046, cracks 36, edges of more than two faces 182.

| Band | Piece length max (mm) | Pieces | Visible pieces per direction (mean) | Time (s) | Double diffraction: pairs | pairs used per direction (mean) | time (s) |
|---|---|---|---|---|---|---|---|
| S | 204.6 | 50186 | 5317 | 17.4 | 1226552 | 1615 | 13.3 |
| Ku | 41.4 | 51457 | 5678 | 17.6 | 2070764 | 51638 | 35.9 |

## RCS at the band centre, S2 vs S3 (dBsm; median = solid-angle weighted; edges alone = their own RCS)

| Band | Pol | Median S2 | Median S3 | 5 % quantile S2 | 5 % quantile S3 | Min S2 | Min S3 | Max S3 | Median edges alone | Median double diffraction alone |
|---|---|---|---|---|---|---|---|---|---|---|
| S | HH | -9.0 | -8.3 | -21.4 | -20.4 | -53.5 | -52.9 | 19.7 | -16.6 | -46.7 |
| S | VV | -9.3 | -8.2 | -21.4 | -20.5 | -54.9 | -56.4 | 19.9 | -16.4 | -43.6 |
| S | HV | -22.1 | -19.3 | -35.6 | -33.3 | -77.3 | -63.3 | -0.8 | -22.6 | -47.8 |
| Ku | HH | -7.5 | -7.4 | -19.3 | -19.2 | -54.5 | -55.6 | 28.7 | -27.3 | -48.1 |
| Ku | VV | -7.6 | -7.5 | -19.4 | -19.2 | -58.3 | -71.5 | 28.7 | -26.7 | -47.6 |
| Ku | HV | -18.3 | -18.1 | -31.3 | -31.2 | -78.2 | -65.3 | 0.4 | -31.9 | -53.2 |

Maps: `US_B_S3_S_HH.png`, `US_B_S3_S_VV.png`, `US_B_S3_S_HV.png`, `US_B_S3_Ku_HH.png`, `US_B_S3_Ku_VV.png`, `US_B_S3_Ku_HV.png`.
