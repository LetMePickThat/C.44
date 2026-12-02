# S2 checks -- SBR engine against closed forms

SER_CALCULATOR 0.6.0; 2026-11-30 22:35; seen from the nose (u = +Y OBJ, H = +Z, V = +X); up to 3 bounces; tolerance 1.0 dB on the expected polarisations; the others are given relative to the expected one.

| Case | Band | f (GHz) | Closed form (dBsm) | Expected pols (dBsm) | Gap (dB) | Other pols, rel. (dB) | Within |
|---|---|---|---|---|---|---|---|
| dihedral 0.3 x 0.3 m, fold along V | S | 2.600 | 11.85 | HH 11.58, VV 12.26 | 0.41 | HV -312 | yes |
| dihedral 0.3 x 0.3 m, fold along V | S | 2.633 | 11.96 | HH 11.66, VV 12.39 | 0.43 | HV -312 | yes |
| dihedral 0.3 x 0.3 m, fold along V | S | 2.666 | 12.07 | HH 11.76, VV 12.49 | 0.42 | HV -312 | yes |
| dihedral 0.3 x 0.3 m, fold along V | S | 2.699 | 12.17 | HH 11.91, VV 12.56 | 0.38 | HV -312 | yes |
| dihedral 0.3 x 0.3 m, fold along V | S | 2.732 | 12.28 | HH 12.08, VV 12.60 | 0.32 | HV -312 | yes |
| dihedral 0.3 x 0.3 m, fold along V | S | 2.765 | 12.38 | HH 12.27, VV 12.62 | 0.24 | HV -312 | yes |
| dihedral 0.3 x 0.3 m, fold along V | S | 2.798 | 12.49 | HH 12.47, VV 12.63 | 0.14 | HV -312 | yes |
| dihedral 0.3 x 0.3 m, fold along V | S | 2.831 | 12.59 | HH 12.67, VV 12.63 | 0.08 | HV -313 | yes |
| dihedral 0.3 x 0.3 m, fold along V | S | 2.864 | 12.69 | HH 12.87, VV 12.63 | 0.18 | HV -313 | yes |
| dihedral 0.3 x 0.3 m, fold along V | S | 2.897 | 12.79 | HH 13.05, VV 12.64 | 0.26 | HV -313 | yes |
| dihedral 0.3 x 0.3 m, fold along V | S | 2.930 | 12.89 | HH 13.21, VV 12.68 | 0.33 | HV -313 | yes |
| dihedral 0.3 x 0.3 m, fold along V | Ku | 13.500 | 26.16 | HH 26.31, VV 26.18 | 0.15 | HV -326 | yes |
| dihedral 0.3 x 0.3 m, fold along V | Ku | 13.600 | 26.22 | HH 26.37, VV 26.24 | 0.15 | HV -326 | yes |
| dihedral 0.3 x 0.3 m, fold along V | Ku | 13.700 | 26.29 | HH 26.39, VV 26.36 | 0.10 | HV -326 | yes |
| dihedral 0.3 x 0.3 m, fold along V | Ku | 13.800 | 26.35 | HH 26.39, VV 26.48 | 0.13 | HV -326 | yes |
| dihedral 0.3 x 0.3 m, fold along V | Ku | 13.900 | 26.41 | HH 26.43, VV 26.57 | 0.16 | HV -326 | yes |
| dihedral 0.3 x 0.3 m, fold along V | Ku | 14.000 | 26.47 | HH 26.52, VV 26.61 | 0.13 | HV -326 | yes |
| dihedral 0.3 x 0.3 m, fold along V | Ku | 14.100 | 26.54 | HH 26.64, VV 26.61 | 0.10 | HV -327 | yes |
| dihedral 0.3 x 0.3 m, fold along V | Ku | 14.200 | 26.60 | HH 26.74, VV 26.62 | 0.15 | HV -327 | yes |
| dihedral 0.3 x 0.3 m, fold along V | Ku | 14.300 | 26.66 | HH 26.81, VV 26.68 | 0.15 | HV -327 | yes |
| dihedral 0.3 x 0.3 m, fold along V | Ku | 14.400 | 26.72 | HH 26.82, VV 26.79 | 0.11 | HV -327 | yes |
| dihedral 0.3 x 0.3 m, fold along V | Ku | 14.500 | 26.78 | HH 26.83, VV 26.91 | 0.13 | HV -327 | yes |
| dihedral rolled 45 deg | S | 2.600 | 11.85 | HV 11.84, VH 11.84 | 0.01 | HH -23, VV -23 | yes |
| dihedral rolled 45 deg | S | 2.633 | 11.96 | HV 11.95, VH 11.95 | 0.01 | HH -24, VV -24 | yes |
| dihedral rolled 45 deg | S | 2.666 | 12.07 | HV 12.05, VH 12.05 | 0.01 | HH -25, VV -25 | yes |
| dihedral rolled 45 deg | S | 2.699 | 12.17 | HV 12.16, VH 12.16 | 0.01 | HH -27, VV -27 | yes |
| dihedral rolled 45 deg | S | 2.732 | 12.28 | HV 12.27, VH 12.27 | 0.01 | HH -29, VV -29 | yes |
| dihedral rolled 45 deg | S | 2.765 | 12.38 | HV 12.37, VH 12.37 | 0.01 | HH -32, VV -32 | yes |
| dihedral rolled 45 deg | S | 2.798 | 12.49 | HV 12.47, VH 12.47 | 0.01 | HH -38, VV -38 | yes |
| dihedral rolled 45 deg | S | 2.831 | 12.59 | HV 12.58, VH 12.58 | 0.01 | HH -58, VV -58 | yes |
| dihedral rolled 45 deg | S | 2.864 | 12.69 | HV 12.68, VH 12.68 | 0.01 | HH -40, VV -40 | yes |
| dihedral rolled 45 deg | S | 2.897 | 12.79 | HV 12.78, VH 12.78 | 0.01 | HH -33, VV -33 | yes |
| dihedral rolled 45 deg | S | 2.930 | 12.89 | HV 12.87, VH 12.87 | 0.01 | HH -30, VV -30 | yes |
| dihedral rolled 45 deg | Ku | 13.500 | 26.16 | HV 26.17, VH 26.17 | 0.01 | HH -43, VV -43 | yes |
| dihedral rolled 45 deg | Ku | 13.600 | 26.22 | HV 26.24, VH 26.24 | 0.01 | HH -38, VV -38 | yes |
| dihedral rolled 45 deg | Ku | 13.700 | 26.29 | HV 26.30, VH 26.30 | 0.01 | HH -36, VV -36 | yes |
| dihedral rolled 45 deg | Ku | 13.800 | 26.35 | HV 26.36, VH 26.36 | 0.01 | HH -37, VV -37 | yes |
| dihedral rolled 45 deg | Ku | 13.900 | 26.41 | HV 26.42, VH 26.42 | 0.01 | HH -39, VV -39 | yes |
| dihedral rolled 45 deg | Ku | 14.000 | 26.47 | HV 26.49, VH 26.49 | 0.01 | HH -44, VV -44 | yes |
| dihedral rolled 45 deg | Ku | 14.100 | 26.54 | HV 26.55, VH 26.55 | 0.01 | HH -62, VV -62 | yes |
| dihedral rolled 45 deg | Ku | 14.200 | 26.60 | HV 26.61, VH 26.61 | 0.01 | HH -43, VV -43 | yes |
| dihedral rolled 45 deg | Ku | 14.300 | 26.66 | HV 26.67, VH 26.67 | 0.01 | HH -39, VV -39 | yes |
| dihedral rolled 45 deg | Ku | 14.400 | 26.72 | HV 26.73, VH 26.73 | 0.01 | HH -37, VV -37 | yes |
| dihedral rolled 45 deg | Ku | 14.500 | 26.78 | HV 26.79, VH 26.79 | 0.01 | HH -37, VV -37 | yes |
| square trihedral, edge 0.3 m | S | 2.600 | 13.61 | HH 13.53, VV 13.58 | 0.08 | HV -51 | yes |
| square trihedral, edge 0.3 m | S | 2.633 | 13.72 | HH 13.64, VV 13.69 | 0.08 | HV -51 | yes |
| square trihedral, edge 0.3 m | S | 2.666 | 13.83 | HH 13.74, VV 13.80 | 0.09 | HV -51 | yes |
| square trihedral, edge 0.3 m | S | 2.699 | 13.94 | HH 13.85, VV 13.90 | 0.09 | HV -52 | yes |
| square trihedral, edge 0.3 m | S | 2.732 | 14.04 | HH 13.95, VV 14.01 | 0.09 | HV -52 | yes |
| square trihedral, edge 0.3 m | S | 2.765 | 14.15 | HH 14.06, VV 14.12 | 0.08 | HV -52 | yes |
| square trihedral, edge 0.3 m | S | 2.798 | 14.25 | HH 14.17, VV 14.23 | 0.08 | HV -52 | yes |
| square trihedral, edge 0.3 m | S | 2.831 | 14.35 | HH 14.29, VV 14.34 | 0.06 | HV -52 | yes |
| square trihedral, edge 0.3 m | S | 2.864 | 14.45 | HH 14.40, VV 14.46 | 0.05 | HV -51 | yes |
| square trihedral, edge 0.3 m | S | 2.897 | 14.55 | HH 14.52, VV 14.57 | 0.03 | HV -51 | yes |
| square trihedral, edge 0.3 m | S | 2.930 | 14.65 | HH 14.63, VV 14.68 | 0.03 | HV -51 | yes |
| square trihedral, edge 0.3 m | Ku | 13.500 | 27.92 | HH 27.91, VV 27.93 | 0.01 | HV -61 | yes |
| square trihedral, edge 0.3 m | Ku | 13.600 | 27.98 | HH 27.98, VV 27.99 | 0.01 | HV -61 | yes |
| square trihedral, edge 0.3 m | Ku | 13.700 | 28.05 | HH 28.04, VV 28.05 | 0.01 | HV -61 | yes |
| square trihedral, edge 0.3 m | Ku | 13.800 | 28.11 | HH 28.10, VV 28.12 | 0.01 | HV -61 | yes |
| square trihedral, edge 0.3 m | Ku | 13.900 | 28.17 | HH 28.17, VV 28.18 | 0.01 | HV -61 | yes |
| square trihedral, edge 0.3 m | Ku | 14.000 | 28.23 | HH 28.23, VV 28.24 | 0.01 | HV -60 | yes |
| square trihedral, edge 0.3 m | Ku | 14.100 | 28.30 | HH 28.29, VV 28.31 | 0.01 | HV -59 | yes |
| square trihedral, edge 0.3 m | Ku | 14.200 | 28.36 | HH 28.35, VV 28.37 | 0.01 | HV -59 | yes |
| square trihedral, edge 0.3 m | Ku | 14.300 | 28.42 | HH 28.41, VV 28.43 | 0.01 | HV -58 | yes |
| square trihedral, edge 0.3 m | Ku | 14.400 | 28.48 | HH 28.47, VV 28.49 | 0.01 | HV -58 | yes |
| square trihedral, edge 0.3 m | Ku | 14.500 | 28.54 | HH 28.53, VV 28.55 | 0.01 | HV -58 | yes |

Largest gap: 0.43 dB (within the 1.0 dB tolerance).

## First bounce of S2 against S1

200 directions spread over the distinct ones of each model, both bands, every frequency; S2 bounce 1 (HH and VV) against the S1 engine.

| Model | Band | Max relative gap of S (HH, VV) | Max |HV| at bounce 1 / max |S| |
|---|---|---|---|
| FR | S | 1.14e-06 | 1.9e-08 |
| FR | Ku | 5.53e-06 | 1.4e-08 |
| FR_B | S | 1.07e-06 | 1.2e-08 |
| FR_B | Ku | 8.29e-06 | 1.2e-08 |
| US | S | 7.26e-07 | 2.0e-08 |
| US | Ku | 2.47e-06 | 1.3e-08 |
| US_B | S | 7.77e-07 | 1.8e-08 |
| US_B | Ku | 2.68e-06 | 7.1e-09 |

Largest relative gap of the first bounce: 8.3e-06 (criterion 1e-4).
