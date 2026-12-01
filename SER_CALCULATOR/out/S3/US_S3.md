# S3 -- US: edge (fringe) correction added to S2

SER_CALCULATOR 0.7.0; 2026-12-01 09:24; method keller_minus_po; symmetries used: mirror x -> -x (YZ plane); GPU (NVIDIA Warp); total 1.48 min.

## Edges

Sharp convex edges (normals >= 30.0 deg apart): 40252 (107.5 m); open-sheet edges: 3749 (12.6 m). Left out: concave 7070, cracks 20, edges of more than two faces 6.

| Band | Piece length max (mm) | Pieces | Visible pieces per direction (mean) | Time (s) | Double diffraction: pairs | pairs used per direction (mean) | time (s) |
|---|---|---|---|---|---|---|---|
| S | 204.6 | 44049 | 5274 | 17.9 | 1158876 | 396 | 11.7 |
| Ku | 41.4 | 44576 | 5359 | 17.7 | 1383460 | 14133 | 21.3 |

## RCS at the band centre, S2 vs S3 (dBsm; median = solid-angle weighted; edges alone = their own RCS)

| Band | Pol | Median S2 | Median S3 | 5 % quantile S2 | 5 % quantile S3 | Min S2 | Min S3 | Max S3 | Median edges alone | Median double diffraction alone |
|---|---|---|---|---|---|---|---|---|---|---|
| S | HH | -7.6 | -7.1 | -19.5 | -19.0 | -49.5 | -50.2 | 11.9 | -17.8 | -50.1 |
| S | VV | -7.3 | -6.9 | -18.9 | -18.4 | -46.6 | -44.7 | 11.8 | -17.8 | -49.1 |
| S | HV | -21.4 | -19.1 | -35.0 | -33.3 | -69.5 | -73.9 | -2.0 | -23.3 | -54.6 |
| Ku | HH | -6.8 | -6.8 | -18.4 | -18.2 | -45.9 | -49.6 | 19.5 | -26.9 | -48.8 |
| Ku | VV | -6.9 | -6.8 | -18.5 | -18.4 | -60.2 | -47.6 | 20.1 | -26.6 | -48.8 |
| Ku | HV | -17.7 | -17.7 | -30.1 | -30.0 | -65.2 | -62.9 | 0.6 | -32.0 | -54.0 |

Maps: `US_S3_S_HH.png`, `US_S3_S_VV.png`, `US_S3_S_HV.png`, `US_S3_Ku_HH.png`, `US_S3_Ku_VV.png`, `US_S3_Ku_HV.png`.
