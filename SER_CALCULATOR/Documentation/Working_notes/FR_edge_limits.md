# FR: effect of the open edge limits (points 10 and 11 of the review)

Grid of the 1 deg extract (`data/FR_S2_S3_1deg.npz`, 65160 directions); shares, percentiles solid-angle weighted; dBsm, sigma = 4 pi |S|^2. Values validated by the user 4 Dec 2026: TW_DB 10 dB, cone 20 deg, edges >= 2 lambda, EDGE_DB 10 dB; script values: straight lines within 1 deg, surviving minima 10 dB under the 3 x 3 median.

Edges: 26443 convex (158.77 m) + 4002 open (18.21 m) mesh edges -> 27503 straight lines; longest 0.200 m; lines >= 0.1 / 0.2 / 0.5 m: 12 / 0 / 0.

## Point 10: guided waves, upper bound (added incoherently, no shadowing)

Change of the total = 10 log10(1 + sigma_tw / sigma_S3); 'centre' against S3 at the band centre, 'band mean' against P3b.

| Band | lines used (length) | Pol | centre > 1 dB | > 3 dB | 95 % (dB) | max (dB) | band mean > 1 dB | > 3 dB | 95 % (dB) | max (dB) |
|---|---|---|---|---|---|---|---|---|---|---|
| S | 0 (0.00 m) | HH | 0.00 % | 0.00 % | 0.00 | 0.0 | 0.00 % | 0.00 % | 0.00 | 0.0 |
| S | 0 (0.00 m) | VV | 0.00 % | 0.00 % | 0.00 | 0.0 | 0.00 % | 0.00 % | 0.00 | 0.0 |
| S | 0 (0.00 m) | HV | 0.00 % | 0.00 % | 0.00 | 0.0 | 0.00 % | 0.00 % | 0.00 | 0.0 |
| C | 12 (1.86 m) | HH | 0.01 % | 0.01 % | 0.00 | 4.4 | 0.00 % | 0.00 % | 0.00 | 0.1 |
| C | 12 (1.86 m) | VV | 0.02 % | 0.01 % | 0.00 | 6.8 | 0.00 % | 0.00 % | 0.00 | 0.0 |
| C | 12 (1.86 m) | HV | 0.10 % | 0.00 % | 0.00 | 18.1 | 0.00 % | 0.00 % | 0.00 | 16.4 |
| X | 72 (6.11 m) | HH | 0.09 % | 0.02 % | 0.01 | 6.5 | 0.00 % | 0.00 % | 0.01 | 0.1 |
| X | 72 (6.11 m) | VV | 0.06 % | 0.03 % | 0.01 | 9.7 | 0.00 % | 0.00 % | 0.00 | 0.1 |
| X | 72 (6.11 m) | HV | 0.47 % | 0.08 % | 0.08 | 22.7 | 0.00 % | 0.00 % | 0.04 | 12.3 |
| Ku | 88 (6.98 m) | HH | 0.14 % | 0.05 % | 0.03 | 11.5 | 0.00 % | 0.00 % | 0.01 | 0.2 |
| Ku | 88 (6.98 m) | VV | 0.15 % | 0.05 % | 0.02 | 13.3 | 0.00 % | 0.00 % | 0.01 | 0.2 |
| Ku | 88 (6.98 m) | HV | 1.59 % | 0.43 % | 0.27 | 32.1 | 0.03 % | 0.00 % | 0.15 | 18.4 |

## Point 11: where the edge lobes (flanks, nulls) can matter

Centre: edges dominant |Se|^2 > |S2|^2, counting |Se|^2 > |S2|^2 - 10 dB. Band mean: P3b - P2b > 3 dB (edges dominant) / > 0.41 dB (counting). Surviving minima: P3b more than 10 dB under the median of its 3 x 3 neighbours, among the directions where the edges count in the band mean (share of the sphere).

| Band | Pol | centre dominant | centre counting | band mean dominant | band mean counting | surviving minima (all) | surviving minima where edges count |
|---|---|---|---|---|---|---|---|
| S | HH | 6.3 % | 45.4 % | 0.7 % | 45.4 % | 0.00 % | 0.00 % |
| S | VV | 8.0 % | 49.0 % | 1.2 % | 48.3 % | 0.00 % | 0.00 % |
| S | HV | 45.7 % | 85.8 % | 45.8 % | 86.4 % | 0.36 % | 0.33 % |
| C | HH | 3.1 % | 23.9 % | 0.0 % | 22.7 % | 0.00 % | 0.00 % |
| C | VV | 4.2 % | 28.7 % | 0.0 % | 32.5 % | 0.00 % | 0.00 % |
| C | HV | 26.1 % | 72.0 % | 14.9 % | 67.1 % | 0.41 % | 0.40 % |
| X | HH | 2.4 % | 17.9 % | 0.0 % | 18.6 % | 0.00 % | 0.00 % |
| X | VV | 3.0 % | 22.7 % | 0.0 % | 27.1 % | 0.00 % | 0.00 % |
| X | HV | 24.3 % | 65.9 % | 11.7 % | 67.6 % | 0.82 % | 0.56 % |
| Ku | HH | 1.8 % | 14.9 % | 0.0 % | 13.1 % | 0.00 % | 0.00 % |
| Ku | VV | 2.1 % | 18.0 % | 0.0 % | 18.9 % | 0.00 % | 0.00 % |
| Ku | HV | 16.4 % | 55.7 % | 5.4 % | 55.2 % | 0.61 % | 0.49 % |

Total 23 s.
