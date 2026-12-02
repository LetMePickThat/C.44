# S3 -- US_B: edge (fringe) correction added to S2

SER_CALCULATOR 0.7.0; 2026-12-02 23:16; method keller_minus_po; symmetries used: mirror el -> -el (plane nose / az 90); materials: perfect conductor everywhere; GPU (NVIDIA Warp); total 1.93 min; bands computed in this run: S, Ku.

## Edges

Sharp convex edges (normals >= 30.0 deg apart): 45191 (162.5 m); open-sheet edges: 4851 (19.7 m). Left out: concave 9046, cracks 36, edges of more than two faces 182.

| Band | Piece length max (mm) | Pieces | Visible pieces per direction (mean) | Time (s) | Double diffraction: pairs | pairs used per direction (mean) | time (s) |
|---|---|---|---|---|---|---|---|
| S | 204.6 | 50186 | 5435 | 18.5 | 1226552 | 1670 | 14.4 |
| Ku | 41.4 | 51457 | 5798 | 18.9 | 2070764 | 52526 | 39.7 |

## RCS at the band center, S2 vs S3 (dBsm; median = solid-angle weighted; edges alone = their own RCS)

| Band | Pol | Median S2 | Median S3 | 5 % quantile S2 | 5 % quantile S3 | Min S2 | Min S3 | Max S3 | Median edges alone | Median double diffraction alone |
|---|---|---|---|---|---|---|---|---|---|---|
| S | HH | -9.0 | -8.3 | -21.3 | -20.4 | -56.5 | -54.2 | 19.7 | -16.6 | -46.7 |
| S | VV | -9.2 | -8.2 | -21.5 | -20.5 | -54.1 | -57.8 | 19.9 | -16.4 | -43.6 |
| S | HV | -22.0 | -19.3 | -35.5 | -33.3 | -71.1 | -68.7 | -0.8 | -22.6 | -47.8 |
| Ku | HH | -7.5 | -7.4 | -19.4 | -19.2 | -50.8 | -43.9 | 28.7 | -27.3 | -48.1 |
| Ku | VV | -7.6 | -7.5 | -19.5 | -19.2 | -62.6 | -62.5 | 28.7 | -26.7 | -47.6 |
| Ku | HV | -18.2 | -18.1 | -31.1 | -31.1 | -70.5 | -67.3 | 0.3 | -31.9 | -53.2 |

Maps: `US_B_S3_S_HH.png`, `US_B_S3_S_VV.png`, `US_B_S3_S_HV.png`, `US_B_S3_Ku_HH.png`, `US_B_S3_Ku_VV.png`, `US_B_S3_Ku_HV.png`.
