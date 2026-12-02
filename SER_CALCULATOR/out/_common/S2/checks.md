# S2 checks -- SBR engine against closed forms

SER_CALCULATOR 0.7.0; 2026-12-02 19:18; seen from the nose (u = +Z OBJ, H = +X, V = +Y); up to 3 bounces; tolerance 1.0 dB on the expected polarisations; the others are given relative to the expected one.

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
| dihedral rolled 45 deg | S | 2.600 | 11.85 | HV 11.78, VH 11.78 | 0.07 | HH -23, VV -23 | yes |
| dihedral rolled 45 deg | S | 2.633 | 11.96 | HV 11.89, VH 11.89 | 0.07 | HH -24, VV -24 | yes |
| dihedral rolled 45 deg | S | 2.666 | 12.07 | HV 12.00, VH 12.00 | 0.07 | HH -25, VV -25 | yes |
| dihedral rolled 45 deg | S | 2.699 | 12.17 | HV 12.11, VH 12.11 | 0.07 | HH -27, VV -27 | yes |
| dihedral rolled 45 deg | S | 2.732 | 12.28 | HV 12.21, VH 12.21 | 0.07 | HH -29, VV -29 | yes |
| dihedral rolled 45 deg | S | 2.765 | 12.38 | HV 12.32, VH 12.32 | 0.07 | HH -32, VV -32 | yes |
| dihedral rolled 45 deg | S | 2.798 | 12.49 | HV 12.42, VH 12.42 | 0.07 | HH -38, VV -38 | yes |
| dihedral rolled 45 deg | S | 2.831 | 12.59 | HV 12.52, VH 12.52 | 0.07 | HH -58, VV -58 | yes |
| dihedral rolled 45 deg | S | 2.864 | 12.69 | HV 12.62, VH 12.62 | 0.07 | HH -40, VV -40 | yes |
| dihedral rolled 45 deg | S | 2.897 | 12.79 | HV 12.72, VH 12.72 | 0.07 | HH -33, VV -33 | yes |
| dihedral rolled 45 deg | S | 2.930 | 12.89 | HV 12.82, VH 12.82 | 0.07 | HH -30, VV -30 | yes |
| dihedral rolled 45 deg | Ku | 13.500 | 26.16 | HV 26.16, VH 26.16 | 0.00 | HH -43, VV -43 | yes |
| dihedral rolled 45 deg | Ku | 13.600 | 26.22 | HV 26.22, VH 26.22 | 0.00 | HH -38, VV -38 | yes |
| dihedral rolled 45 deg | Ku | 13.700 | 26.29 | HV 26.29, VH 26.29 | 0.00 | HH -36, VV -36 | yes |
| dihedral rolled 45 deg | Ku | 13.800 | 26.35 | HV 26.35, VH 26.35 | 0.00 | HH -37, VV -37 | yes |
| dihedral rolled 45 deg | Ku | 13.900 | 26.41 | HV 26.41, VH 26.41 | 0.00 | HH -39, VV -39 | yes |
| dihedral rolled 45 deg | Ku | 14.000 | 26.47 | HV 26.48, VH 26.48 | 0.00 | HH -44, VV -44 | yes |
| dihedral rolled 45 deg | Ku | 14.100 | 26.54 | HV 26.54, VH 26.54 | 0.00 | HH -62, VV -62 | yes |
| dihedral rolled 45 deg | Ku | 14.200 | 26.60 | HV 26.60, VH 26.60 | 0.00 | HH -43, VV -43 | yes |
| dihedral rolled 45 deg | Ku | 14.300 | 26.66 | HV 26.66, VH 26.66 | 0.00 | HH -39, VV -39 | yes |
| dihedral rolled 45 deg | Ku | 14.400 | 26.72 | HV 26.72, VH 26.72 | 0.00 | HH -37, VV -37 | yes |
| dihedral rolled 45 deg | Ku | 14.500 | 26.78 | HV 26.78, VH 26.78 | 0.00 | HH -37, VV -37 | yes |
| square trihedral, edge 0.3 m | S | 2.600 | 13.61 | HH 13.58, VV 13.53 | 0.08 | HV -51 | yes |
| square trihedral, edge 0.3 m | S | 2.633 | 13.72 | HH 13.69, VV 13.64 | 0.08 | HV -51 | yes |
| square trihedral, edge 0.3 m | S | 2.666 | 13.83 | HH 13.80, VV 13.75 | 0.08 | HV -51 | yes |
| square trihedral, edge 0.3 m | S | 2.699 | 13.94 | HH 13.90, VV 13.85 | 0.08 | HV -51 | yes |
| square trihedral, edge 0.3 m | S | 2.732 | 14.04 | HH 14.01, VV 13.96 | 0.08 | HV -50 | yes |
| square trihedral, edge 0.3 m | S | 2.765 | 14.15 | HH 14.12, VV 14.07 | 0.08 | HV -50 | yes |
| square trihedral, edge 0.3 m | S | 2.798 | 14.25 | HH 14.23, VV 14.18 | 0.07 | HV -50 | yes |
| square trihedral, edge 0.3 m | S | 2.831 | 14.35 | HH 14.34, VV 14.29 | 0.06 | HV -50 | yes |
| square trihedral, edge 0.3 m | S | 2.864 | 14.45 | HH 14.45, VV 14.41 | 0.04 | HV -50 | yes |
| square trihedral, edge 0.3 m | S | 2.897 | 14.55 | HH 14.57, VV 14.52 | 0.03 | HV -51 | yes |
| square trihedral, edge 0.3 m | S | 2.930 | 14.65 | HH 14.68, VV 14.63 | 0.03 | HV -51 | yes |
| square trihedral, edge 0.3 m | Ku | 13.500 | 27.92 | HH 27.92, VV 27.95 | 0.03 | HV -59 | yes |
| square trihedral, edge 0.3 m | Ku | 13.600 | 27.98 | HH 27.99, VV 28.01 | 0.03 | HV -59 | yes |
| square trihedral, edge 0.3 m | Ku | 13.700 | 28.05 | HH 28.05, VV 28.07 | 0.02 | HV -59 | yes |
| square trihedral, edge 0.3 m | Ku | 13.800 | 28.11 | HH 28.11, VV 28.13 | 0.03 | HV -59 | yes |
| square trihedral, edge 0.3 m | Ku | 13.900 | 28.17 | HH 28.17, VV 28.20 | 0.03 | HV -58 | yes |
| square trihedral, edge 0.3 m | Ku | 14.000 | 28.23 | HH 28.24, VV 28.26 | 0.03 | HV -58 | yes |
| square trihedral, edge 0.3 m | Ku | 14.100 | 28.30 | HH 28.30, VV 28.32 | 0.03 | HV -57 | yes |
| square trihedral, edge 0.3 m | Ku | 14.200 | 28.36 | HH 28.36, VV 28.38 | 0.03 | HV -57 | yes |
| square trihedral, edge 0.3 m | Ku | 14.300 | 28.42 | HH 28.42, VV 28.45 | 0.03 | HV -57 | yes |
| square trihedral, edge 0.3 m | Ku | 14.400 | 28.48 | HH 28.48, VV 28.51 | 0.03 | HV -57 | yes |
| square trihedral, edge 0.3 m | Ku | 14.500 | 28.54 | HH 28.54, VV 28.56 | 0.02 | HV -57 | yes |

Largest gap: 0.43 dB (within the 1.0 dB tolerance).

## First bounce of S2 against S1

200 directions spread over the distinct ones of each model, both bands, every frequency; S2 bounce 1 (HH and VV) against the S1 engine.

| Model | Band | Max relative gap of S (HH, VV) | Max |HV| at bounce 1 / max |S| |
|---|---|---|---|
| FR | S | 1.90e-06 | 1.8e-08 |
| FR | Ku | 1.58e-05 | 1.2e-08 |
| FR_B | S | 2.89e-06 | 1.1e-08 |
| FR_B | Ku | 1.92e-05 | 9.7e-09 |
| US | S | 1.21e-06 | 4.5e-08 |
| US | Ku | 6.51e-06 | 3.2e-08 |
| US_B | S | 1.25e-06 | 5.2e-08 |
| US_B | Ku | 6.93e-06 | 1.3e-08 |
| CYL_D50_L100 | S | 1.97e-06 | 1.3e-08 |
| CYL_D50_L100 | Ku | 1.85e-05 | 1.0e-09 |
| CYL_D25_L100 | S | 2.29e-06 | 2.2e-08 |
| CYL_D25_L100 | Ku | 1.85e-05 | 2.8e-09 |
| F-117A | S | 6.08e-06 | 1.7e-08 |
| F-117A | Ku | 5.60e-05 | 5.2e-09 |

Largest relative gap of the first bounce: 5.6e-05 (criterion 1e-4).
