# S3 -- US: edge (fringe) correction added to S2

SER_CALCULATOR 0.7.0; 2026-12-02 23:09; method keller_minus_po; symmetries used: mirror el -> -el (plane nose / az 90); materials: perfect conductor everywhere; GPU (NVIDIA Warp); total 1.69 min; bands computed in this run: S, Ku.

## Edges

Sharp convex edges (normals >= 30.0 deg apart): 40252 (107.5 m); open-sheet edges: 3749 (12.6 m). Left out: concave 7070, cracks 20, edges of more than two faces 6.

| Band | Piece length max (mm) | Pieces | Visible pieces per direction (mean) | Time (s) | Double diffraction: pairs | pairs used per direction (mean) | time (s) |
|---|---|---|---|---|---|---|---|
| S | 204.6 | 44049 | 5376 | 19.7 | 1158876 | 436 | 13.1 |
| Ku | 41.4 | 44576 | 5463 | 19.9 | 1383460 | 14713 | 24.6 |

## RCS at the band center, S2 vs S3 (dBsm; median = solid-angle weighted; edges alone = their own RCS)

| Band | Pol | Median S2 | Median S3 | 5 % quantile S2 | 5 % quantile S3 | Min S2 | Min S3 | Max S3 | Median edges alone | Median double diffraction alone |
|---|---|---|---|---|---|---|---|---|---|---|
| S | HH | -7.7 | -7.1 | -19.6 | -19.0 | -55.6 | -52.0 | 11.9 | -17.8 | -50.0 |
| S | VV | -7.4 | -6.9 | -18.9 | -18.3 | -55.5 | -48.5 | 11.8 | -17.8 | -49.1 |
| S | HV | -21.5 | -19.2 | -35.0 | -33.4 | -64.9 | -73.9 | -2.0 | -23.3 | -54.4 |
| Ku | HH | -6.8 | -6.8 | -18.4 | -18.3 | -51.3 | -65.5 | 19.5 | -26.9 | -48.8 |
| Ku | VV | -6.8 | -6.7 | -18.6 | -18.5 | -55.7 | -45.4 | 20.1 | -26.6 | -48.8 |
| Ku | HV | -17.7 | -17.6 | -30.3 | -30.3 | -60.3 | -60.8 | 0.8 | -32.0 | -54.0 |

Maps: `US_S3_S_HH.png`, `US_S3_S_VV.png`, `US_S3_S_HV.png`, `US_S3_Ku_HH.png`, `US_S3_Ku_VV.png`, `US_S3_Ku_HV.png`.
