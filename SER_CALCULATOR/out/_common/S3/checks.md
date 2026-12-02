# S3 checks -- PO + edges against the method of moments

SER_CALCULATOR 0.7.0; 2026-12-02 19:13; edge method keller_minus_po, double diffraction True; criteria: 1.0 dB in the specular lobe; outside it up to 70 deg from the normal, median <= 1.5 dB and max <= 4.0 dB; beyond 70 deg (grazing) documented only; points below reference max -40 dB left out.

Method of moments against the Mie series (PEC sphere, ka = 1.5): +0.079 dB.

## S: plate 0.3 m (2.77 lambda) at 2.765 GHz; method of moments 2296 unknowns (98 s); specular lobe |angle| <= 10.4 deg

Closed forms: normal 4 pi A^2 / lambda^2 = 9.37 dBsm; edge-on, one edge L^2 / pi = -15.43 dBsm (VV: E along the edge in the plate plane; HH = 0 edge-on, E normal to a zero-thickness plate; two edges interfering: 0 to -9.41 dBsm).

| Angle from normal (deg) | Pol | MoM (dBsm) | PO (dBsm) | PO gap (dB) | PO + edges (dBsm) | PO + edges gap (dB) | Criterion |
|---|---|---|---|---|---|---|---|
| 0 | HH | 9.41 | 9.48 | +0.07 | 9.61 | +0.19 | specular, <= 1 dB: yes |
| 5 | HH | 5.91 | 5.78 | -0.14 | 6.02 | +0.11 | specular, <= 1 dB: yes |
| 10 | HH | -10.50 | -19.52 | -9.03 | -11.72 | -1.22 | specular, <= 1 dB: **no** |
| 15 | HH | -4.60 | -4.09 | +0.51 | -4.39 | +0.21 | off, <= 4 dB: yes |
| 20 | HH | -15.97 | -19.06 | -3.09 | -16.35 | -0.38 | off, <= 4 dB: yes |
| 25 | HH | -8.12 | -9.42 | -1.31 | -7.56 | +0.56 | off, <= 4 dB: yes |
| 30 | HH | -8.87 | -14.47 | -5.60 | -9.80 | -0.93 | off, <= 4 dB: yes |
| 35 | HH | -12.68 | -15.64 | -2.95 | -12.88 | -0.19 | off, <= 4 dB: yes |
| 40 | HH | -13.92 | -14.03 | -0.11 | -13.83 | +0.09 | off, <= 4 dB: yes |
| 45 | HH | -21.60 | -34.20 | -12.60 | -18.48 | +3.12 | off, <= 4 dB: yes |
| 50 | HH | -13.66 | -19.31 | -5.65 | -12.52 | +1.14 | off, <= 4 dB: yes |
| 55 | HH | -9.69 | -18.76 | -9.08 | -10.68 | -0.99 | off, <= 4 dB: yes |
| 60 | HH | -8.66 | -30.65 | -21.99 | -11.22 | -2.56 | off, <= 4 dB: yes |
| 65 | HH | -9.47 | -36.64 | -27.18 | -11.54 | -2.07 | off, <= 4 dB: yes |
| 70 | HH | -11.90 | -24.29 | -12.38 | -12.63 | -0.72 | off, <= 4 dB: yes |
| 75 | HH | -16.12 | -27.62 | -11.50 | -15.33 | +0.79 | grazing, documented |
| 80 | HH | -22.80 | -39.64 | -16.83 | -16.39 | +6.41 | grazing, documented |
| 85 | HH | -34.71 | -36.57 | -1.86 | -17.01 | +17.70 | null, left out |
| 90 | HH | -300.00 | -300.00 | +0.00 | -159.92 | +140.08 | null, left out |

| 0 | VV | 9.41 | 9.48 | +0.07 | 9.61 | +0.19 | specular, <= 1 dB: yes |
| 5 | VV | 5.82 | 5.78 | -0.04 | 5.95 | +0.13 | specular, <= 1 dB: yes |
| 10 | VV | -12.69 | -19.52 | -6.83 | -14.17 | -1.48 | specular, <= 1 dB: **no** |
| 15 | VV | -4.03 | -4.09 | -0.05 | -3.61 | +0.43 | off, <= 4 dB: yes |
| 20 | VV | -12.81 | -19.06 | -6.25 | -13.68 | -0.86 | off, <= 4 dB: yes |
| 25 | VV | -8.35 | -9.42 | -1.07 | -8.53 | -0.18 | off, <= 4 dB: yes |
| 30 | VV | -12.20 | -14.47 | -2.28 | -11.42 | +0.78 | off, <= 4 dB: yes |
| 35 | VV | -13.36 | -15.64 | -2.28 | -12.71 | +0.65 | off, <= 4 dB: yes |
| 40 | VV | -10.84 | -14.03 | -3.18 | -11.73 | -0.88 | off, <= 4 dB: yes |
| 45 | VV | -14.49 | -34.20 | -19.71 | -15.31 | -0.82 | off, <= 4 dB: yes |
| 50 | VV | -13.55 | -19.31 | -5.76 | -13.94 | -0.38 | off, <= 4 dB: yes |
| 55 | VV | -14.25 | -18.76 | -4.51 | -13.70 | +0.55 | off, <= 4 dB: yes |
| 60 | VV | -17.61 | -30.65 | -13.04 | -15.57 | +2.04 | off, <= 4 dB: yes |
| 65 | VV | -15.27 | -36.64 | -21.38 | -15.47 | -0.20 | off, <= 4 dB: yes |
| 70 | VV | -12.49 | -24.29 | -11.80 | -14.73 | -2.24 | off, <= 4 dB: yes |
| 75 | VV | -11.51 | -27.62 | -16.11 | -15.38 | -3.86 | grazing, documented |
| 80 | VV | -11.47 | -39.64 | -28.16 | -16.43 | -4.95 | grazing, documented |
| 85 | VV | -11.72 | -36.57 | -24.86 | -17.04 | -5.33 | grazing, documented |
| 90 | VV | -11.84 | -300.00 | -288.16 | -15.43 | -3.59 | grazing, documented |

HH: median off-specular gap 0.83 dB (<= 1.5: yes); VV: median off-specular gap 0.71 dB (<= 1.5: yes).

## Ku: plate 0.1 m (4.67 lambda) at 14.000 GHz; method of moments 6533 unknowns (168 s); specular lobe |angle| <= 6.1 deg

Closed forms: normal 4 pi A^2 / lambda^2 = 4.38 dBsm; edge-on, one edge L^2 / pi = -24.97 dBsm (VV: E along the edge in the plate plane; HH = 0 edge-on, E normal to a zero-thickness plate; two edges interfering: 0 to -18.95 dBsm).

| Angle from normal (deg) | Pol | MoM (dBsm) | PO (dBsm) | PO gap (dB) | PO + edges (dBsm) | PO + edges gap (dB) | Criterion |
|---|---|---|---|---|---|---|---|
| 0 | HH | 4.41 | 4.60 | +0.19 | 4.68 | +0.27 | specular, <= 1 dB: yes |
| 5 | HH | -8.36 | -9.46 | -1.10 | -8.92 | -0.56 | specular, <= 1 dB: yes |
| 10 | HH | -10.93 | -10.58 | +0.35 | -10.85 | +0.08 | off, <= 4 dB: yes |
| 15 | HH | -12.83 | -13.62 | -0.79 | -12.73 | +0.10 | off, <= 4 dB: yes |
| 20 | HH | -21.20 | -19.58 | +1.62 | -19.56 | +1.64 | off, <= 4 dB: yes |
| 25 | HH | -26.67 | -36.72 | -10.05 | -25.34 | +1.32 | off, <= 4 dB: yes |
| 30 | HH | -17.97 | -21.60 | -3.63 | -18.53 | -0.56 | off, <= 4 dB: yes |
| 35 | HH | -22.86 | -22.13 | +0.73 | -21.94 | +0.92 | off, <= 4 dB: yes |
| 40 | HH | -26.17 | -29.82 | -3.65 | -22.56 | +3.61 | off, <= 4 dB: yes |
| 45 | HH | -19.31 | -28.11 | -8.80 | -21.34 | -2.03 | off, <= 4 dB: yes |
| 50 | HH | -25.16 | -27.20 | -2.04 | -24.21 | +0.95 | off, <= 4 dB: yes |
| 55 | HH | -28.40 | -30.26 | -1.86 | -28.10 | +0.30 | off, <= 4 dB: yes |
| 60 | HH | -24.20 | -30.48 | -6.28 | -21.48 | +2.71 | off, <= 4 dB: yes |
| 65 | HH | -19.10 | -33.25 | -14.15 | -20.69 | -1.58 | off, <= 4 dB: yes |
| 70 | HH | -19.03 | -57.99 | -38.96 | -21.47 | -2.45 | off, <= 4 dB: yes |
| 75 | HH | -22.16 | -37.06 | -14.90 | -22.39 | -0.23 | grazing, documented |
| 80 | HH | -28.43 | -47.14 | -18.70 | -25.20 | +3.23 | grazing, documented |
| 85 | HH | -40.23 | -64.99 | -24.76 | -25.55 | +14.67 | null, left out |
| 90 | HH | -300.00 | -300.00 | +0.00 | -169.47 | +130.53 | null, left out |

| 0 | VV | 4.41 | 4.60 | +0.19 | 4.68 | +0.27 | specular, <= 1 dB: yes |
| 5 | VV | -8.71 | -9.46 | -0.75 | -9.19 | -0.48 | specular, <= 1 dB: yes |
| 10 | VV | -10.34 | -10.58 | -0.24 | -10.30 | +0.04 | off, <= 4 dB: yes |
| 15 | VV | -13.42 | -13.62 | -0.20 | -13.28 | +0.13 | off, <= 4 dB: yes |
| 20 | VV | -19.28 | -19.58 | -0.30 | -18.64 | +0.64 | off, <= 4 dB: yes |
| 25 | VV | -24.92 | -36.72 | -11.80 | -24.34 | +0.58 | off, <= 4 dB: yes |
| 30 | VV | -19.26 | -21.60 | -2.34 | -19.98 | -0.72 | off, <= 4 dB: yes |
| 35 | VV | -21.00 | -22.13 | -1.13 | -20.21 | +0.79 | off, <= 4 dB: yes |
| 40 | VV | -24.71 | -29.82 | -5.10 | -23.82 | +0.89 | off, <= 4 dB: yes |
| 45 | VV | -21.62 | -28.11 | -6.49 | -23.75 | -2.12 | off, <= 4 dB: yes |
| 50 | VV | -24.43 | -27.20 | -2.77 | -22.57 | +1.86 | off, <= 4 dB: yes |
| 55 | VV | -23.73 | -30.26 | -6.53 | -24.00 | -0.28 | off, <= 4 dB: yes |
| 60 | VV | -24.14 | -30.48 | -6.34 | -23.59 | +0.55 | off, <= 4 dB: yes |
| 65 | VV | -23.44 | -33.25 | -9.81 | -24.78 | -1.34 | off, <= 4 dB: yes |
| 70 | VV | -26.85 | -57.99 | -31.13 | -25.89 | +0.96 | off, <= 4 dB: yes |
| 75 | VV | -25.52 | -37.06 | -11.54 | -24.62 | +0.90 | grazing, documented |
| 80 | VV | -23.01 | -47.14 | -24.13 | -25.18 | -2.17 | grazing, documented |
| 85 | VV | -22.08 | -64.99 | -42.91 | -25.54 | -3.46 | grazing, documented |
| 90 | VV | -21.88 | -300.00 | -278.12 | -24.97 | -3.09 | grazing, documented |

HH: median off-specular gap 1.32 dB (<= 1.5: yes); VV: median off-specular gap 0.72 dB (<= 1.5: yes).

All criteria met: **no**.
