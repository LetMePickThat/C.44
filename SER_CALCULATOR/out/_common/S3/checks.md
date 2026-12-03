# S3 checks -- PO + edges against the method of moments

SER_CALCULATOR 0.7.0; 2026-12-03 01:46; edge method keller_minus_po, double diffraction True; criteria: 1.0 dB in the specular lobe; outside it up to 70 deg from the normal, median <= 1.5 dB and max <= 4.0 dB; beyond 70 deg (grazing) documented only; points below reference max -40 dB left out.

Method of moments against the Mie series (PEC sphere, ka = 1.5): +0.079 dB.

## S: plate 0.3 m (3.00 lambda) at 3.000 GHz; method of moments 2821 unknowns (0 s); specular lobe |angle| <= 9.6 deg

Closed forms: normal 4 pi A^2 / lambda^2 = 10.08 dBsm; edge-on, one edge L^2 / pi = -15.43 dBsm (VV: E along the edge in the plate plane; HH = 0 edge-on, E normal to a zero-thickness plate; two edges interfering: 0 to -9.41 dBsm).

| Angle from normal (deg) | Pol | MoM (dBsm) | PO (dBsm) | PO gap (dB) | PO + edges (dBsm) | PO + edges gap (dB) | Criterion |
|---|---|---|---|---|---|---|---|
| 0 | HH | 9.88 | 10.29 | +0.41 | 10.20 | +0.32 | specular, <= 1 dB: yes |
| 5 | HH | 5.42 | 5.81 | +0.39 | 5.73 | +0.31 | specular, <= 1 dB: yes |
| 10 | HH | -10.86 | -17.33 | -6.46 | -11.49 | -0.63 | off, <= 4 dB: yes |
| 15 | HH | -3.05 | -4.09 | -1.04 | -3.36 | -0.31 | off, <= 4 dB: yes |
| 20 | HH | -18.98 | -19.23 | -0.25 | -17.02 | +1.96 | off, <= 4 dB: yes |
| 25 | HH | -9.46 | -8.82 | +0.64 | -8.50 | +0.96 | off, <= 4 dB: yes |
| 30 | HH | -12.53 | -30.77 | -18.24 | -12.78 | -0.25 | off, <= 4 dB: yes |
| 35 | HH | -8.40 | -12.28 | -3.88 | -9.35 | -0.95 | off, <= 4 dB: yes |
| 40 | HH | -14.16 | -24.16 | -10.00 | -15.68 | -1.52 | off, <= 4 dB: yes |
| 45 | HH | -18.92 | -17.71 | +1.21 | -16.85 | +2.07 | off, <= 4 dB: yes |
| 50 | HH | -15.89 | -17.82 | -1.94 | -13.82 | +2.07 | off, <= 4 dB: yes |
| 55 | HH | -11.72 | -31.30 | -19.58 | -12.27 | -0.55 | off, <= 4 dB: yes |
| 60 | HH | -8.69 | -21.47 | -12.77 | -10.47 | -1.78 | off, <= 4 dB: yes |
| 65 | HH | -8.62 | -22.00 | -13.38 | -10.81 | -2.19 | off, <= 4 dB: yes |
| 70 | HH | -10.82 | -27.69 | -16.87 | -12.24 | -1.42 | off, <= 4 dB: yes |
| 75 | HH | -15.05 | -35.31 | -20.26 | -15.36 | -0.31 | grazing, documented |
| 80 | HH | -21.81 | -47.39 | -25.58 | -15.34 | +6.47 | grazing, documented |
| 85 | HH | -33.79 | -88.73 | -54.94 | -15.40 | +18.38 | null, left out |
| 90 | HH | -300.00 | -300.00 | +0.00 | -159.92 | +140.08 | null, left out |

| 0 | VV | 9.88 | 10.29 | +0.41 | 10.20 | +0.32 | specular, <= 1 dB: yes |
| 5 | VV | 5.61 | 5.81 | +0.19 | 5.74 | +0.13 | specular, <= 1 dB: yes |
| 10 | VV | -14.33 | -17.33 | -2.99 | -13.21 | +1.12 | off, <= 4 dB: yes |
| 15 | VV | -4.02 | -4.09 | -0.06 | -3.82 | +0.20 | off, <= 4 dB: yes |
| 20 | VV | -14.62 | -19.23 | -4.61 | -14.00 | +0.62 | off, <= 4 dB: yes |
| 25 | VV | -8.63 | -8.82 | -0.19 | -7.78 | +0.85 | off, <= 4 dB: yes |
| 30 | VV | -14.61 | -30.77 | -16.16 | -15.78 | -1.17 | off, <= 4 dB: yes |
| 35 | VV | -10.49 | -12.28 | -1.79 | -10.56 | -0.06 | off, <= 4 dB: yes |
| 40 | VV | -15.46 | -24.16 | -8.70 | -14.68 | +0.78 | off, <= 4 dB: yes |
| 45 | VV | -14.04 | -17.71 | -3.67 | -13.53 | +0.51 | off, <= 4 dB: yes |
| 50 | VV | -13.57 | -17.82 | -4.25 | -13.53 | +0.04 | off, <= 4 dB: yes |
| 55 | VV | -14.71 | -31.30 | -16.59 | -15.31 | -0.60 | off, <= 4 dB: yes |
| 60 | VV | -13.06 | -21.47 | -8.41 | -14.27 | -1.21 | off, <= 4 dB: yes |
| 65 | VV | -13.35 | -22.00 | -8.65 | -14.52 | -1.17 | off, <= 4 dB: yes |
| 70 | VV | -16.04 | -27.69 | -11.65 | -15.40 | +0.64 | off, <= 4 dB: yes |
| 75 | VV | -19.63 | -35.31 | -15.68 | -15.38 | +4.25 | grazing, documented |
| 80 | VV | -20.49 | -47.39 | -26.90 | -15.37 | +5.12 | grazing, documented |
| 85 | VV | -19.35 | -88.73 | -69.38 | -15.43 | +3.92 | grazing, documented |
| 90 | VV | -18.83 | -300.00 | -281.17 | -15.43 | +3.40 | grazing, documented |

HH: median off-specular gap 1.42 dB (<= 1.5: yes); VV: median off-specular gap 0.64 dB (<= 1.5: yes).

## S: diamond plate, side 0.3 m (3.00 lambda), edges swept 67.5 deg, at 3.000 GHz; method of moments 2821 unknowns (0 s); cut in the plate plane from the nose; edge normals at 67.5 and 112.5 deg, lobe +-9.6 deg

Closed form at an edge normal, one edge, E along it: L^2 / pi = -15.43 dBsm. HH: E in the plate plane (the edge returns); VV: E normal to the plate (vanishes, documented). PO is zero in the plate plane.

| Angle from nose (deg) | Pol | MoM (dBsm) | PO + edges (dBsm) | Gap (dB) | Criterion |
|---|---|---|---|---|---|
| 0 | HH | -24.61 | -34.33 | -9.72 | documented |
| 1 | HH | -24.84 | -34.46 | -9.62 | documented |
| 2 | HH | -25.55 | -34.86 | -9.31 | documented |
| 3 | HH | -26.65 | -35.54 | -8.89 | documented |
| 4 | HH | -27.83 | -36.53 | -8.70 | documented |
| 5 | HH | -28.21 | -37.87 | -9.66 | documented |
| 6 | HH | -27.03 | -39.63 | -12.60 | documented |
| 7 | HH | -24.97 | -41.93 | -16.96 | documented |
| 8 | HH | -22.89 | -44.95 | -22.06 | documented |
| 9 | HH | -21.13 | -48.84 | -27.71 | documented |
| 10 | HH | -19.74 | -52.05 | -32.31 | documented |
| 11 | HH | -18.68 | -50.28 | -31.59 | documented |
| 12 | HH | -17.93 | -46.98 | -29.06 | documented |
| 13 | HH | -17.44 | -44.44 | -26.99 | documented |
| 14 | HH | -17.21 | -42.55 | -25.34 | documented |
| 15 | HH | -17.21 | -41.12 | -23.90 | documented |
| 16 | HH | -17.44 | -40.02 | -22.58 | documented |
| 17 | HH | -17.88 | -39.20 | -21.33 | documented |
| 18 | HH | -18.51 | -38.67 | -20.16 | documented |
| 19 | HH | -19.31 | -38.43 | -19.11 | documented |
| 20 | HH | -20.25 | -38.53 | -18.28 | documented |
| 21 | HH | -21.28 | -39.06 | -17.79 | documented |
| 22 | HH | -22.31 | -40.15 | -17.85 | documented |
| 23 | HH | -23.28 | -42.07 | -18.79 | documented |
| 24 | HH | -24.18 | -45.44 | -21.26 | documented |
| 25 | HH | -25.07 | -52.78 | -27.71 | documented |
| 26 | HH | -26.07 | -59.07 | -33.00 | documented |
| 27 | HH | -27.34 | -46.60 | -19.26 | documented |
| 28 | HH | -28.99 | -41.79 | -12.80 | documented |
| 29 | HH | -30.76 | -39.02 | -8.26 | documented |
| 30 | HH | -31.31 | -37.38 | -6.06 | documented |
| 31 | HH | -29.49 | -36.56 | -7.07 | documented |
| 32 | HH | -26.76 | -36.50 | -9.74 | documented |
| 33 | HH | -24.33 | -37.27 | -12.94 | documented |
| 34 | HH | -22.41 | -39.13 | -16.71 | documented |
| 35 | HH | -20.99 | -42.80 | -21.81 | documented |
| 36 | HH | -20.00 | -51.31 | -31.31 | documented |
| 37 | HH | -19.42 | -50.50 | -31.08 | documented |
| 38 | HH | -19.24 | -42.24 | -23.00 | documented |
| 39 | HH | -19.45 | -38.56 | -19.11 | documented |
| 40 | HH | -20.07 | -36.73 | -16.66 | documented |
| 41 | HH | -21.07 | -36.07 | -15.00 | documented |
| 42 | HH | -22.38 | -36.33 | -13.95 | documented |
| 43 | HH | -23.78 | -37.28 | -13.49 | documented |
| 44 | HH | -24.90 | -38.41 | -13.51 | documented |
| 45 | HH | -25.49 | -38.93 | -13.43 | documented |
| 46 | HH | -25.82 | -38.76 | -12.94 | documented |
| 47 | HH | -26.21 | -38.89 | -12.68 | documented |
| 48 | HH | -26.47 | -40.25 | -13.78 | documented |
| 49 | HH | -25.66 | -42.52 | -16.86 | documented |
| 50 | HH | -23.63 | -40.14 | -16.51 | documented |
| 51 | HH | -21.41 | -35.15 | -13.75 | documented |
| 52 | HH | -19.71 | -31.63 | -11.91 | documented |
| 53 | HH | -18.77 | -29.55 | -10.78 | documented |
| 54 | HH | -18.64 | -28.74 | -10.10 | documented |
| 55 | HH | -19.37 | -29.26 | -9.88 | documented |
| 56 | HH | -20.98 | -31.60 | -10.62 | documented |
| 57 | HH | -23.12 | -37.99 | -14.87 | documented |
| 58 | HH | -24.43 | -45.58 | -21.16 | edge-normal lobe, <= 2 dB: **no** |
| 59 | HH | -24.00 | -32.03 | -8.03 | edge-normal lobe, <= 2 dB: **no** |
| 60 | HH | -23.48 | -26.94 | -3.46 | edge-normal lobe, <= 2 dB: **no** |
| 61 | HH | -24.08 | -23.86 | +0.22 | edge-normal lobe, <= 2 dB: yes |
| 62 | HH | -25.22 | -21.64 | +3.58 | edge-normal lobe, <= 2 dB: **no** |
| 63 | HH | -23.31 | -19.79 | +3.52 | edge-normal lobe, <= 2 dB: **no** |
| 64 | HH | -19.32 | -18.17 | +1.15 | edge-normal lobe, <= 2 dB: yes |
| 65 | HH | -16.23 | -16.80 | -0.58 | edge-normal lobe, <= 2 dB: yes |
| 66 | HH | -14.35 | -15.79 | -1.44 | edge-normal lobe, <= 2 dB: yes |
| 67 | HH | -13.56 | -15.21 | -1.65 | edge-normal lobe, <= 2 dB: yes |
| 68 | HH | -13.78 | -15.12 | -1.34 | edge-normal lobe, <= 2 dB: yes |
| 69 | HH | -14.97 | -15.51 | -0.54 | edge-normal lobe, <= 2 dB: yes |
| 70 | HH | -16.97 | -16.32 | +0.64 | edge-normal lobe, <= 2 dB: yes |
| 71 | HH | -18.99 | -17.46 | +1.53 | edge-normal lobe, <= 2 dB: yes |
| 72 | HH | -19.66 | -18.79 | +0.87 | edge-normal lobe, <= 2 dB: yes |
| 73 | HH | -19.42 | -20.30 | -0.87 | edge-normal lobe, <= 2 dB: yes |
| 74 | HH | -19.92 | -22.23 | -2.31 | edge-normal lobe, <= 2 dB: **no** |
| 75 | HH | -22.16 | -25.13 | -2.97 | edge-normal lobe, <= 2 dB: **no** |
| 76 | HH | -27.39 | -30.02 | -2.63 | edge-normal lobe, <= 2 dB: **no** |
| 77 | HH | -31.91 | -36.20 | -4.29 | edge-normal lobe, <= 2 dB: **no** |
| 78 | HH | -25.62 | -31.67 | -6.05 | documented |
| 79 | HH | -22.82 | -28.16 | -5.34 | documented |
| 80 | HH | -22.77 | -27.10 | -4.33 | documented |
| 81 | HH | -25.16 | -27.58 | -2.42 | documented |
| 82 | HH | -29.97 | -28.80 | +1.17 | documented |
| 83 | HH | -29.87 | -29.64 | +0.23 | documented |
| 84 | HH | -26.18 | -29.83 | -3.65 | documented |
| 85 | HH | -25.15 | -30.51 | -5.36 | documented |
| 86 | HH | -26.65 | -32.42 | -5.77 | documented |
| 87 | HH | -29.79 | -33.97 | -4.18 | documented |
| 88 | HH | -28.86 | -31.83 | -2.97 | documented |
| 89 | HH | -25.70 | -29.34 | -3.64 | documented |
| 90 | HH | -24.57 | -28.46 | -3.90 | documented |
| 91 | HH | -25.70 | -29.34 | -3.64 | documented |
| 92 | HH | -28.86 | -31.83 | -2.97 | documented |
| 93 | HH | -29.79 | -33.97 | -4.18 | documented |
| 94 | HH | -26.65 | -32.42 | -5.77 | documented |
| 95 | HH | -25.15 | -30.51 | -5.36 | documented |
| 96 | HH | -26.18 | -29.83 | -3.65 | documented |
| 97 | HH | -29.87 | -29.64 | +0.23 | documented |
| 98 | HH | -29.97 | -28.80 | +1.17 | documented |
| 99 | HH | -25.16 | -27.58 | -2.42 | documented |
| 100 | HH | -22.77 | -27.10 | -4.33 | documented |
| 101 | HH | -22.82 | -28.16 | -5.34 | documented |
| 102 | HH | -25.62 | -31.67 | -6.05 | documented |
| 103 | HH | -31.91 | -36.20 | -4.29 | edge-normal lobe, <= 2 dB: **no** |
| 104 | HH | -27.39 | -30.02 | -2.63 | edge-normal lobe, <= 2 dB: **no** |
| 105 | HH | -22.16 | -25.13 | -2.97 | edge-normal lobe, <= 2 dB: **no** |
| 106 | HH | -19.92 | -22.23 | -2.31 | edge-normal lobe, <= 2 dB: **no** |
| 107 | HH | -19.42 | -20.30 | -0.87 | edge-normal lobe, <= 2 dB: yes |
| 108 | HH | -19.66 | -18.79 | +0.87 | edge-normal lobe, <= 2 dB: yes |
| 109 | HH | -18.99 | -17.46 | +1.53 | edge-normal lobe, <= 2 dB: yes |
| 110 | HH | -16.97 | -16.32 | +0.64 | edge-normal lobe, <= 2 dB: yes |
| 111 | HH | -14.97 | -15.51 | -0.54 | edge-normal lobe, <= 2 dB: yes |
| 112 | HH | -13.78 | -15.12 | -1.34 | edge-normal lobe, <= 2 dB: yes |
| 113 | HH | -13.56 | -15.21 | -1.65 | edge-normal lobe, <= 2 dB: yes |
| 114 | HH | -14.35 | -15.79 | -1.44 | edge-normal lobe, <= 2 dB: yes |
| 115 | HH | -16.23 | -16.80 | -0.58 | edge-normal lobe, <= 2 dB: yes |
| 116 | HH | -19.32 | -18.17 | +1.15 | edge-normal lobe, <= 2 dB: yes |
| 117 | HH | -23.31 | -19.79 | +3.52 | edge-normal lobe, <= 2 dB: **no** |
| 118 | HH | -25.22 | -21.64 | +3.58 | edge-normal lobe, <= 2 dB: **no** |
| 119 | HH | -24.08 | -23.86 | +0.22 | edge-normal lobe, <= 2 dB: yes |
| 120 | HH | -23.48 | -26.94 | -3.46 | edge-normal lobe, <= 2 dB: **no** |
| 121 | HH | -24.00 | -32.03 | -8.03 | edge-normal lobe, <= 2 dB: **no** |
| 122 | HH | -24.43 | -45.58 | -21.16 | edge-normal lobe, <= 2 dB: **no** |
| 123 | HH | -23.12 | -37.99 | -14.87 | documented |
| 124 | HH | -20.98 | -31.60 | -10.62 | documented |
| 125 | HH | -19.37 | -29.26 | -9.88 | documented |
| 126 | HH | -18.64 | -28.74 | -10.10 | documented |
| 127 | HH | -18.77 | -29.55 | -10.78 | documented |
| 128 | HH | -19.71 | -31.63 | -11.91 | documented |
| 129 | HH | -21.41 | -35.15 | -13.75 | documented |
| 130 | HH | -23.63 | -40.14 | -16.51 | documented |
| 131 | HH | -25.66 | -42.52 | -16.86 | documented |
| 132 | HH | -26.47 | -40.25 | -13.78 | documented |
| 133 | HH | -26.21 | -38.89 | -12.68 | documented |
| 134 | HH | -25.82 | -38.76 | -12.94 | documented |
| 135 | HH | -25.49 | -38.93 | -13.43 | documented |
| 136 | HH | -24.90 | -38.41 | -13.51 | documented |
| 137 | HH | -23.78 | -37.28 | -13.49 | documented |
| 138 | HH | -22.38 | -36.33 | -13.95 | documented |
| 139 | HH | -21.07 | -36.07 | -15.00 | documented |
| 140 | HH | -20.07 | -36.73 | -16.66 | documented |
| 141 | HH | -19.45 | -38.56 | -19.11 | documented |
| 142 | HH | -19.24 | -42.24 | -23.00 | documented |
| 143 | HH | -19.42 | -50.50 | -31.08 | documented |
| 144 | HH | -20.00 | -51.31 | -31.31 | documented |
| 145 | HH | -20.99 | -42.80 | -21.81 | documented |
| 146 | HH | -22.41 | -39.13 | -16.71 | documented |
| 147 | HH | -24.33 | -37.27 | -12.94 | documented |
| 148 | HH | -26.76 | -36.50 | -9.74 | documented |
| 149 | HH | -29.49 | -36.56 | -7.07 | documented |
| 150 | HH | -31.31 | -37.38 | -6.06 | documented |
| 151 | HH | -30.76 | -39.02 | -8.26 | documented |
| 152 | HH | -28.99 | -41.79 | -12.80 | documented |
| 153 | HH | -27.34 | -46.60 | -19.26 | documented |
| 154 | HH | -26.07 | -59.07 | -33.00 | documented |
| 155 | HH | -25.07 | -52.78 | -27.71 | documented |
| 156 | HH | -24.18 | -45.44 | -21.26 | documented |
| 157 | HH | -23.28 | -42.07 | -18.79 | documented |
| 158 | HH | -22.31 | -40.15 | -17.85 | documented |
| 159 | HH | -21.28 | -39.06 | -17.79 | documented |
| 160 | HH | -20.25 | -38.53 | -18.28 | documented |
| 161 | HH | -19.31 | -38.43 | -19.11 | documented |
| 162 | HH | -18.51 | -38.67 | -20.16 | documented |
| 163 | HH | -17.88 | -39.20 | -21.33 | documented |
| 164 | HH | -17.44 | -40.02 | -22.58 | documented |
| 165 | HH | -17.21 | -41.12 | -23.90 | documented |
| 166 | HH | -17.21 | -42.55 | -25.34 | documented |
| 167 | HH | -17.44 | -44.44 | -26.99 | documented |
| 168 | HH | -17.93 | -46.98 | -29.06 | documented |
| 169 | HH | -18.68 | -50.28 | -31.59 | documented |
| 170 | HH | -19.74 | -52.05 | -32.31 | documented |
| 171 | HH | -21.13 | -48.84 | -27.71 | documented |
| 172 | HH | -22.89 | -44.95 | -22.06 | documented |
| 173 | HH | -24.97 | -41.93 | -16.96 | documented |
| 174 | HH | -27.03 | -39.63 | -12.60 | documented |
| 175 | HH | -28.21 | -37.87 | -9.66 | documented |
| 176 | HH | -27.83 | -36.53 | -8.70 | documented |
| 177 | HH | -26.65 | -35.54 | -8.89 | documented |
| 178 | HH | -25.55 | -34.86 | -9.31 | documented |
| 179 | HH | -24.84 | -34.46 | -9.62 | documented |
| 180 | HH | -24.61 | -34.33 | -9.72 | documented |

| 0 | VV | -300.00 | -33.13 | +266.87 | documented |
| 1 | VV | -300.00 | -33.24 | +266.76 | documented |
| 2 | VV | -300.00 | -33.56 | +266.44 | documented |
| 3 | VV | -300.00 | -34.11 | +265.89 | documented |
| 4 | VV | -300.00 | -34.90 | +265.10 | documented |
| 5 | VV | -300.00 | -35.94 | +264.06 | documented |
| 6 | VV | -300.00 | -37.27 | +262.73 | documented |
| 7 | VV | -300.00 | -38.94 | +261.06 | documented |
| 8 | VV | -300.00 | -41.03 | +258.97 | documented |
| 9 | VV | -300.00 | -43.66 | +256.34 | documented |
| 10 | VV | -300.00 | -46.94 | +253.06 | documented |
| 11 | VV | -300.00 | -50.07 | +249.93 | documented |
| 12 | VV | -300.00 | -49.63 | +250.37 | documented |
| 13 | VV | -300.00 | -46.52 | +253.48 | documented |
| 14 | VV | -300.00 | -43.68 | +256.32 | documented |
| 15 | VV | -300.00 | -41.49 | +258.51 | documented |
| 16 | VV | -300.00 | -39.83 | +260.17 | documented |
| 17 | VV | -300.00 | -38.60 | +261.40 | documented |
| 18 | VV | -300.00 | -37.75 | +262.25 | documented |
| 19 | VV | -300.00 | -37.27 | +262.73 | documented |
| 20 | VV | -300.00 | -37.16 | +262.84 | documented |
| 21 | VV | -300.00 | -37.47 | +262.53 | documented |
| 22 | VV | -300.00 | -38.29 | +261.71 | documented |
| 23 | VV | -300.00 | -41.09 | +258.91 | documented |
| 24 | VV | -300.00 | -44.39 | +255.61 | documented |
| 25 | VV | -300.00 | -49.44 | +250.56 | documented |
| 26 | VV | -300.00 | -48.36 | +251.64 | documented |
| 27 | VV | -300.00 | -42.78 | +257.22 | documented |
| 28 | VV | -300.00 | -39.09 | +260.91 | documented |
| 29 | VV | -300.00 | -36.71 | +263.29 | documented |
| 30 | VV | -300.00 | -35.22 | +264.78 | documented |
| 31 | VV | -300.00 | -34.45 | +265.55 | documented |
| 32 | VV | -300.00 | -34.36 | +265.64 | documented |
| 33 | VV | -300.00 | -34.99 | +265.01 | documented |
| 34 | VV | -300.00 | -36.54 | +263.46 | documented |
| 35 | VV | -300.00 | -39.48 | +260.52 | documented |
| 36 | VV | -300.00 | -45.38 | +254.62 | documented |
| 37 | VV | -300.00 | -54.18 | +245.82 | documented |
| 38 | VV | -300.00 | -43.22 | +256.78 | documented |
| 39 | VV | -300.00 | -38.52 | +261.48 | documented |
| 40 | VV | -300.00 | -36.18 | +263.82 | documented |
| 41 | VV | -300.00 | -35.20 | +264.80 | documented |
| 42 | VV | -300.00 | -35.22 | +264.78 | documented |
| 43 | VV | -300.00 | -36.14 | +263.86 | documented |
| 44 | VV | -300.00 | -37.79 | +262.21 | documented |
| 45 | VV | -300.00 | -39.74 | +260.26 | documented |
| 46 | VV | -300.00 | -41.09 | +258.91 | documented |
| 47 | VV | -300.00 | -41.54 | +258.46 | documented |
| 48 | VV | -300.00 | -41.54 | +258.46 | documented |
| 49 | VV | -300.00 | -40.20 | +259.80 | documented |
| 50 | VV | -300.00 | -36.91 | +263.09 | documented |
| 51 | VV | -300.00 | -33.45 | +266.55 | documented |
| 52 | VV | -300.00 | -30.85 | +269.15 | documented |
| 53 | VV | -300.00 | -29.28 | +270.72 | documented |
| 54 | VV | -300.00 | -28.80 | +271.20 | documented |
| 55 | VV | -300.00 | -29.61 | +270.39 | documented |
| 56 | VV | -300.00 | -32.36 | +267.64 | documented |
| 57 | VV | -300.00 | -40.05 | +259.95 | documented |
| 58 | VV | -300.00 | -42.02 | +257.98 | documented |
| 59 | VV | -300.00 | -31.28 | +268.72 | documented |
| 60 | VV | -300.00 | -26.68 | +273.32 | documented |
| 61 | VV | -300.00 | -23.85 | +276.15 | documented |
| 62 | VV | -300.00 | -21.77 | +278.23 | documented |
| 63 | VV | -300.00 | -19.98 | +280.02 | documented |
| 64 | VV | -300.00 | -18.35 | +281.65 | documented |
| 65 | VV | -300.00 | -16.94 | +283.06 | documented |
| 66 | VV | -300.00 | -15.87 | +284.13 | documented |
| 67 | VV | -300.00 | -15.23 | +284.77 | documented |
| 68 | VV | -300.00 | -15.08 | +284.92 | documented |
| 69 | VV | -300.00 | -15.40 | +284.60 | documented |
| 70 | VV | -300.00 | -16.15 | +283.85 | documented |
| 71 | VV | -300.00 | -17.20 | +282.80 | documented |
| 72 | VV | -300.00 | -18.45 | +281.55 | documented |
| 73 | VV | -300.00 | -19.90 | +280.10 | documented |
| 74 | VV | -300.00 | -21.76 | +278.24 | documented |
| 75 | VV | -300.00 | -24.54 | +275.46 | documented |
| 76 | VV | -300.00 | -29.03 | +270.97 | documented |
| 77 | VV | -300.00 | -34.35 | +265.65 | documented |
| 78 | VV | -300.00 | -31.20 | +268.80 | documented |
| 79 | VV | -300.00 | -27.89 | +272.11 | documented |
| 80 | VV | -300.00 | -26.74 | +273.26 | documented |
| 81 | VV | -300.00 | -27.00 | +273.00 | documented |
| 82 | VV | -300.00 | -27.90 | +272.10 | documented |
| 83 | VV | -300.00 | -28.52 | +271.48 | documented |
| 84 | VV | -300.00 | -28.74 | +271.26 | documented |
| 85 | VV | -300.00 | -29.39 | +270.61 | documented |
| 86 | VV | -300.00 | -30.85 | +269.15 | documented |
| 87 | VV | -300.00 | -31.70 | +268.30 | documented |
| 88 | VV | -300.00 | -30.05 | +269.95 | documented |
| 89 | VV | -300.00 | -28.09 | +271.91 | documented |
| 90 | VV | -300.00 | -27.36 | +272.64 | documented |
| 91 | VV | -300.00 | -28.09 | +271.91 | documented |
| 92 | VV | -300.00 | -30.05 | +269.95 | documented |
| 93 | VV | -300.00 | -31.70 | +268.30 | documented |
| 94 | VV | -300.00 | -30.85 | +269.15 | documented |
| 95 | VV | -300.00 | -29.39 | +270.61 | documented |
| 96 | VV | -300.00 | -28.74 | +271.26 | documented |
| 97 | VV | -300.00 | -28.52 | +271.48 | documented |
| 98 | VV | -300.00 | -27.90 | +272.10 | documented |
| 99 | VV | -300.00 | -27.00 | +273.00 | documented |
| 100 | VV | -300.00 | -26.74 | +273.26 | documented |
| 101 | VV | -300.00 | -27.89 | +272.11 | documented |
| 102 | VV | -300.00 | -31.20 | +268.80 | documented |
| 103 | VV | -300.00 | -34.35 | +265.65 | documented |
| 104 | VV | -300.00 | -29.03 | +270.97 | documented |
| 105 | VV | -300.00 | -24.54 | +275.46 | documented |
| 106 | VV | -300.00 | -21.76 | +278.24 | documented |
| 107 | VV | -300.00 | -19.90 | +280.10 | documented |
| 108 | VV | -300.00 | -18.45 | +281.55 | documented |
| 109 | VV | -300.00 | -17.20 | +282.80 | documented |
| 110 | VV | -300.00 | -16.15 | +283.85 | documented |
| 111 | VV | -300.00 | -15.40 | +284.60 | documented |
| 112 | VV | -300.00 | -15.08 | +284.92 | documented |
| 113 | VV | -300.00 | -15.23 | +284.77 | documented |
| 114 | VV | -300.00 | -15.87 | +284.13 | documented |
| 115 | VV | -300.00 | -16.94 | +283.06 | documented |
| 116 | VV | -300.00 | -18.35 | +281.65 | documented |
| 117 | VV | -300.00 | -19.98 | +280.02 | documented |
| 118 | VV | -300.00 | -21.77 | +278.23 | documented |
| 119 | VV | -300.00 | -23.85 | +276.15 | documented |
| 120 | VV | -300.00 | -26.68 | +273.32 | documented |
| 121 | VV | -300.00 | -31.28 | +268.72 | documented |
| 122 | VV | -300.00 | -42.02 | +257.98 | documented |
| 123 | VV | -300.00 | -40.05 | +259.95 | documented |
| 124 | VV | -300.00 | -32.36 | +267.64 | documented |
| 125 | VV | -300.00 | -29.61 | +270.39 | documented |
| 126 | VV | -300.00 | -28.80 | +271.20 | documented |
| 127 | VV | -300.00 | -29.28 | +270.72 | documented |
| 128 | VV | -300.00 | -30.85 | +269.15 | documented |
| 129 | VV | -300.00 | -33.45 | +266.55 | documented |
| 130 | VV | -300.00 | -36.91 | +263.09 | documented |
| 131 | VV | -300.00 | -40.20 | +259.80 | documented |
| 132 | VV | -300.00 | -41.54 | +258.46 | documented |
| 133 | VV | -300.00 | -41.54 | +258.46 | documented |
| 134 | VV | -300.00 | -41.09 | +258.91 | documented |
| 135 | VV | -300.00 | -39.74 | +260.26 | documented |
| 136 | VV | -300.00 | -37.79 | +262.21 | documented |
| 137 | VV | -300.00 | -36.14 | +263.86 | documented |
| 138 | VV | -300.00 | -35.22 | +264.78 | documented |
| 139 | VV | -300.00 | -35.20 | +264.80 | documented |
| 140 | VV | -300.00 | -36.18 | +263.82 | documented |
| 141 | VV | -300.00 | -38.52 | +261.48 | documented |
| 142 | VV | -300.00 | -43.22 | +256.78 | documented |
| 143 | VV | -300.00 | -54.18 | +245.82 | documented |
| 144 | VV | -300.00 | -45.38 | +254.62 | documented |
| 145 | VV | -300.00 | -39.48 | +260.52 | documented |
| 146 | VV | -300.00 | -36.54 | +263.46 | documented |
| 147 | VV | -300.00 | -34.99 | +265.01 | documented |
| 148 | VV | -300.00 | -34.36 | +265.64 | documented |
| 149 | VV | -300.00 | -34.45 | +265.55 | documented |
| 150 | VV | -300.00 | -35.22 | +264.78 | documented |
| 151 | VV | -300.00 | -36.71 | +263.29 | documented |
| 152 | VV | -300.00 | -39.09 | +260.91 | documented |
| 153 | VV | -300.00 | -42.78 | +257.22 | documented |
| 154 | VV | -300.00 | -48.36 | +251.64 | documented |
| 155 | VV | -300.00 | -49.44 | +250.56 | documented |
| 156 | VV | -300.00 | -44.39 | +255.61 | documented |
| 157 | VV | -300.00 | -41.09 | +258.91 | documented |
| 158 | VV | -300.00 | -38.29 | +261.71 | documented |
| 159 | VV | -300.00 | -37.47 | +262.53 | documented |
| 160 | VV | -300.00 | -37.16 | +262.84 | documented |
| 161 | VV | -300.00 | -37.27 | +262.73 | documented |
| 162 | VV | -300.00 | -37.75 | +262.25 | documented |
| 163 | VV | -300.00 | -38.60 | +261.40 | documented |
| 164 | VV | -300.00 | -39.83 | +260.17 | documented |
| 165 | VV | -300.00 | -41.49 | +258.51 | documented |
| 166 | VV | -300.00 | -43.68 | +256.32 | documented |
| 167 | VV | -300.00 | -46.52 | +253.48 | documented |
| 168 | VV | -300.00 | -49.63 | +250.37 | documented |
| 169 | VV | -300.00 | -50.07 | +249.93 | documented |
| 170 | VV | -300.00 | -46.94 | +253.06 | documented |
| 171 | VV | -300.00 | -43.66 | +256.34 | documented |
| 172 | VV | -300.00 | -41.03 | +258.97 | documented |
| 173 | VV | -300.00 | -38.94 | +261.06 | documented |
| 174 | VV | -300.00 | -37.27 | +262.73 | documented |
| 175 | VV | -300.00 | -35.94 | +264.06 | documented |
| 176 | VV | -300.00 | -34.90 | +265.10 | documented |
| 177 | VV | -300.00 | -34.11 | +265.89 | documented |
| 178 | VV | -300.00 | -33.56 | +266.44 | documented |
| 179 | VV | -300.00 | -33.24 | +266.76 | documented |
| 180 | VV | -300.00 | -33.13 | +266.87 | documented |

Diamond S: largest HH gap in the edge-normal lobes 21.16 dB (<= 2: **no**).

## C: plate 0.2 m (4.00 lambda) at 6.000 GHz; method of moments 4961 unknowns (0 s); specular lobe |angle| <= 7.2 deg

Closed forms: normal 4 pi A^2 / lambda^2 = 9.06 dBsm; edge-on, one edge L^2 / pi = -18.95 dBsm (VV: E along the edge in the plate plane; HH = 0 edge-on, E normal to a zero-thickness plate; two edges interfering: 0 to -12.93 dBsm).

| Angle from normal (deg) | Pol | MoM (dBsm) | PO (dBsm) | PO gap (dB) | PO + edges (dBsm) | PO + edges gap (dB) | Criterion |
|---|---|---|---|---|---|---|---|
| 0 | HH | 8.91 | 9.26 | +0.35 | 9.20 | +0.29 | specular, <= 1 dB: yes |
| 5 | HH | 0.17 | 0.29 | +0.13 | 0.24 | +0.07 | specular, <= 1 dB: yes |
| 10 | HH | -3.79 | -4.20 | -0.40 | -3.78 | +0.02 | off, <= 4 dB: yes |
| 15 | HH | -20.02 | -18.50 | +1.52 | -17.79 | +2.23 | off, <= 4 dB: yes |
| 20 | HH | -12.79 | -14.13 | -1.34 | -13.08 | -0.30 | off, <= 4 dB: yes |
| 25 | HH | -10.58 | -12.45 | -1.87 | -10.76 | -0.18 | off, <= 4 dB: yes |
| 30 | HH | -21.34 | -27.26 | -5.92 | -21.34 | +0.00 | off, <= 4 dB: yes |
| 35 | HH | -15.95 | -16.40 | -0.45 | -15.08 | +0.88 | off, <= 4 dB: yes |
| 40 | HH | -14.55 | -23.65 | -9.09 | -15.33 | -0.78 | off, <= 4 dB: yes |
| 45 | HH | -14.64 | -20.69 | -6.05 | -15.75 | -1.11 | off, <= 4 dB: yes |
| 50 | HH | -23.90 | -23.20 | +0.70 | -21.40 | +2.50 | off, <= 4 dB: yes |
| 55 | HH | -20.26 | -22.82 | -2.56 | -18.51 | +1.75 | off, <= 4 dB: yes |
| 60 | HH | -15.22 | -50.27 | -35.05 | -15.63 | -0.42 | off, <= 4 dB: yes |
| 65 | HH | -12.28 | -25.92 | -13.64 | -13.92 | -1.64 | off, <= 4 dB: yes |
| 70 | HH | -13.02 | -33.51 | -20.49 | -15.41 | -2.39 | off, <= 4 dB: yes |
| 75 | HH | -16.60 | -36.50 | -19.90 | -19.92 | -3.33 | grazing, documented |
| 80 | HH | -23.11 | -33.92 | -10.82 | -19.33 | +3.78 | grazing, documented |
| 85 | HH | -35.01 | -40.24 | -5.22 | -18.95 | +16.07 | null, left out |
| 90 | HH | -300.00 | -300.00 | +0.00 | -163.45 | +136.55 | null, left out |

| 0 | VV | 8.91 | 9.26 | +0.35 | 9.20 | +0.29 | specular, <= 1 dB: yes |
| 5 | VV | 0.46 | 0.29 | -0.17 | 0.26 | -0.20 | specular, <= 1 dB: yes |
| 10 | VV | -4.50 | -4.20 | +0.31 | -4.07 | +0.43 | off, <= 4 dB: yes |
| 15 | VV | -17.26 | -18.50 | -1.24 | -15.68 | +1.58 | off, <= 4 dB: yes |
| 20 | VV | -11.90 | -14.13 | -2.23 | -12.93 | -1.03 | off, <= 4 dB: yes |
| 25 | VV | -12.39 | -12.45 | -0.06 | -11.47 | +0.92 | off, <= 4 dB: yes |
| 30 | VV | -19.11 | -27.26 | -8.16 | -18.57 | +0.53 | off, <= 4 dB: yes |
| 35 | VV | -13.97 | -16.40 | -2.43 | -14.48 | -0.52 | off, <= 4 dB: yes |
| 40 | VV | -18.62 | -23.65 | -5.03 | -17.71 | +0.91 | off, <= 4 dB: yes |
| 45 | VV | -16.90 | -20.69 | -3.79 | -16.76 | +0.14 | off, <= 4 dB: yes |
| 50 | VV | -17.63 | -23.20 | -5.58 | -17.40 | +0.23 | off, <= 4 dB: yes |
| 55 | VV | -17.19 | -22.82 | -5.63 | -17.52 | -0.33 | off, <= 4 dB: yes |
| 60 | VV | -18.97 | -50.27 | -31.30 | -19.01 | -0.04 | off, <= 4 dB: yes |
| 65 | VV | -17.13 | -25.92 | -8.80 | -17.95 | -0.82 | off, <= 4 dB: yes |
| 70 | VV | -18.11 | -33.51 | -15.40 | -19.97 | -1.86 | off, <= 4 dB: yes |
| 75 | VV | -21.36 | -36.50 | -15.14 | -19.07 | +2.29 | grazing, documented |
| 80 | VV | -22.97 | -33.92 | -10.96 | -19.38 | +3.59 | grazing, documented |
| 85 | VV | -22.01 | -40.24 | -18.23 | -18.98 | +3.02 | grazing, documented |
| 90 | VV | -21.47 | -300.00 | -278.53 | -18.95 | +2.51 | grazing, documented |

HH: median off-specular gap 0.88 dB (<= 1.5: yes); VV: median off-specular gap 0.53 dB (<= 1.5: yes).

## C: diamond plate, side 0.2 m (4.00 lambda), edges swept 67.5 deg, at 6.000 GHz; method of moments 4961 unknowns (0 s); cut in the plate plane from the nose; edge normals at 67.5 and 112.5 deg, lobe +-7.2 deg

Closed form at an edge normal, one edge, E along it: L^2 / pi = -18.95 dBsm. HH: E in the plate plane (the edge returns); VV: E normal to the plate (vanishes, documented). PO is zero in the plate plane.

| Angle from nose (deg) | Pol | MoM (dBsm) | PO + edges (dBsm) | Gap (dB) | Criterion |
|---|---|---|---|---|---|
| 0 | HH | -29.29 | -40.72 | -11.44 | documented |
| 1 | HH | -29.55 | -40.98 | -11.44 | documented |
| 2 | HH | -30.24 | -41.77 | -11.52 | documented |
| 3 | HH | -31.01 | -43.10 | -12.10 | documented |
| 4 | HH | -31.07 | -44.98 | -13.90 | documented |
| 5 | HH | -29.97 | -47.12 | -17.15 | documented |
| 6 | HH | -28.27 | -48.46 | -20.19 | documented |
| 7 | HH | -26.65 | -47.91 | -21.26 | documented |
| 8 | HH | -25.42 | -46.38 | -20.96 | documented |
| 9 | HH | -24.61 | -45.01 | -20.40 | documented |
| 10 | HH | -24.23 | -44.12 | -19.89 | documented |
| 11 | HH | -24.23 | -43.71 | -19.48 | documented |
| 12 | HH | -24.58 | -43.74 | -19.16 | documented |
| 13 | HH | -25.20 | -44.15 | -18.96 | documented |
| 14 | HH | -25.95 | -44.96 | -19.01 | documented |
| 15 | HH | -26.66 | -46.22 | -19.56 | documented |
| 16 | HH | -27.17 | -48.14 | -20.98 | documented |
| 17 | HH | -27.44 | -51.26 | -23.81 | documented |
| 18 | HH | -27.67 | -57.40 | -29.73 | documented |
| 19 | HH | -28.10 | -73.48 | -45.38 | documented |
| 20 | HH | -28.98 | -54.58 | -25.60 | documented |
| 21 | HH | -30.49 | -49.14 | -18.64 | documented |
| 22 | HH | -32.77 | -46.15 | -13.38 | documented |
| 23 | HH | -35.17 | -44.45 | -9.28 | documented |
| 24 | HH | -34.89 | -43.72 | -8.83 | documented |
| 25 | HH | -32.10 | -43.93 | -11.83 | documented |
| 26 | HH | -29.52 | -45.26 | -15.74 | documented |
| 27 | HH | -27.70 | -48.36 | -20.66 | documented |
| 28 | HH | -26.53 | -56.02 | -29.49 | documented |
| 29 | HH | -25.87 | -59.86 | -33.99 | documented |
| 30 | HH | -25.60 | -48.82 | -23.22 | documented |
| 31 | HH | -25.61 | -44.68 | -19.07 | documented |
| 32 | HH | -25.84 | -42.80 | -16.96 | documented |
| 33 | HH | -26.23 | -42.44 | -16.21 | documented |
| 34 | HH | -26.76 | -43.60 | -16.84 | documented |
| 35 | HH | -27.45 | -46.89 | -19.44 | documented |
| 36 | HH | -28.34 | -54.83 | -26.49 | documented |
| 37 | HH | -29.49 | -53.73 | -24.24 | documented |
| 38 | HH | -30.85 | -46.65 | -15.80 | documented |
| 39 | HH | -31.86 | -43.90 | -12.04 | documented |
| 40 | HH | -31.27 | -43.29 | -12.02 | documented |
| 41 | HH | -29.20 | -44.06 | -14.87 | documented |
| 42 | HH | -27.06 | -45.09 | -18.03 | documented |
| 43 | HH | -25.54 | -44.85 | -19.31 | documented |
| 44 | HH | -24.80 | -44.27 | -19.47 | documented |
| 45 | HH | -24.77 | -45.34 | -20.57 | documented |
| 46 | HH | -25.27 | -49.67 | -24.40 | documented |
| 47 | HH | -25.92 | -48.27 | -22.35 | documented |
| 48 | HH | -26.36 | -41.40 | -15.04 | documented |
| 49 | HH | -26.75 | -37.93 | -11.17 | documented |
| 50 | HH | -27.70 | -36.87 | -9.17 | documented |
| 51 | HH | -29.69 | -38.20 | -8.51 | documented |
| 52 | HH | -32.03 | -43.57 | -11.54 | documented |
| 53 | HH | -31.79 | -57.03 | -25.24 | documented |
| 54 | HH | -30.30 | -40.41 | -10.11 | documented |
| 55 | HH | -30.63 | -36.08 | -5.46 | documented |
| 56 | HH | -34.48 | -34.52 | -0.04 | documented |
| 57 | HH | -57.06 | -34.28 | +22.78 | documented |
| 58 | HH | -35.79 | -34.71 | +1.08 | documented |
| 59 | HH | -31.70 | -36.25 | -4.55 | documented |
| 60 | HH | -32.78 | -41.90 | -9.13 | documented |
| 61 | HH | -35.07 | -41.77 | -6.70 | edge-normal lobe, <= 2 dB: **no** |
| 62 | HH | -28.12 | -30.99 | -2.87 | edge-normal lobe, <= 2 dB: **no** |
| 63 | HH | -23.46 | -25.74 | -2.29 | edge-normal lobe, <= 2 dB: **no** |
| 64 | HH | -21.46 | -22.68 | -1.22 | edge-normal lobe, <= 2 dB: yes |
| 65 | HH | -21.27 | -20.89 | +0.38 | edge-normal lobe, <= 2 dB: yes |
| 66 | HH | -21.67 | -19.88 | +1.78 | edge-normal lobe, <= 2 dB: yes |
| 67 | HH | -20.63 | -19.32 | +1.31 | edge-normal lobe, <= 2 dB: yes |
| 68 | HH | -18.73 | -19.07 | -0.33 | edge-normal lobe, <= 2 dB: yes |
| 69 | HH | -17.82 | -19.27 | -1.45 | edge-normal lobe, <= 2 dB: yes |
| 70 | HH | -18.57 | -20.19 | -1.62 | edge-normal lobe, <= 2 dB: yes |
| 71 | HH | -21.48 | -22.14 | -0.66 | edge-normal lobe, <= 2 dB: yes |
| 72 | HH | -27.68 | -25.41 | +2.27 | edge-normal lobe, <= 2 dB: **no** |
| 73 | HH | -35.02 | -30.39 | +4.63 | edge-normal lobe, <= 2 dB: **no** |
| 74 | HH | -31.66 | -38.51 | -6.86 | edge-normal lobe, <= 2 dB: **no** |
| 75 | HH | -34.41 | -51.06 | -16.65 | documented |
| 76 | HH | -44.26 | -35.88 | +8.37 | documented |
| 77 | HH | -30.29 | -31.30 | -1.02 | documented |
| 78 | HH | -27.08 | -29.86 | -2.78 | documented |
| 79 | HH | -28.07 | -30.91 | -2.84 | documented |
| 80 | HH | -33.85 | -34.83 | -0.98 | documented |
| 81 | HH | -56.64 | -43.83 | +12.81 | documented |
| 82 | HH | -37.62 | -54.04 | -16.42 | documented |
| 83 | HH | -40.70 | -44.65 | -3.94 | documented |
| 84 | HH | -40.37 | -38.20 | +2.17 | documented |
| 85 | HH | -31.47 | -33.91 | -2.44 | documented |
| 86 | HH | -29.43 | -32.47 | -3.04 | documented |
| 87 | HH | -32.01 | -33.79 | -1.78 | documented |
| 88 | HH | -44.35 | -38.38 | +5.98 | documented |
| 89 | HH | -35.94 | -46.02 | -10.08 | documented |
| 90 | HH | -32.36 | -46.65 | -14.29 | documented |
| 91 | HH | -35.94 | -46.02 | -10.08 | documented |
| 92 | HH | -44.35 | -38.38 | +5.98 | documented |
| 93 | HH | -32.01 | -33.79 | -1.78 | documented |
| 94 | HH | -29.43 | -32.47 | -3.04 | documented |
| 95 | HH | -31.47 | -33.91 | -2.44 | documented |
| 96 | HH | -40.37 | -38.20 | +2.17 | documented |
| 97 | HH | -40.70 | -44.65 | -3.94 | documented |
| 98 | HH | -37.62 | -54.04 | -16.42 | documented |
| 99 | HH | -56.64 | -43.83 | +12.81 | documented |
| 100 | HH | -33.85 | -34.83 | -0.98 | documented |
| 101 | HH | -28.07 | -30.91 | -2.84 | documented |
| 102 | HH | -27.08 | -29.86 | -2.78 | documented |
| 103 | HH | -30.29 | -31.30 | -1.02 | documented |
| 104 | HH | -44.26 | -35.88 | +8.37 | documented |
| 105 | HH | -34.41 | -51.06 | -16.65 | documented |
| 106 | HH | -31.66 | -38.51 | -6.86 | edge-normal lobe, <= 2 dB: **no** |
| 107 | HH | -35.02 | -30.39 | +4.63 | edge-normal lobe, <= 2 dB: **no** |
| 108 | HH | -27.68 | -25.41 | +2.27 | edge-normal lobe, <= 2 dB: **no** |
| 109 | HH | -21.48 | -22.14 | -0.66 | edge-normal lobe, <= 2 dB: yes |
| 110 | HH | -18.57 | -20.19 | -1.62 | edge-normal lobe, <= 2 dB: yes |
| 111 | HH | -17.82 | -19.27 | -1.45 | edge-normal lobe, <= 2 dB: yes |
| 112 | HH | -18.73 | -19.07 | -0.33 | edge-normal lobe, <= 2 dB: yes |
| 113 | HH | -20.63 | -19.32 | +1.31 | edge-normal lobe, <= 2 dB: yes |
| 114 | HH | -21.67 | -19.88 | +1.78 | edge-normal lobe, <= 2 dB: yes |
| 115 | HH | -21.27 | -20.89 | +0.38 | edge-normal lobe, <= 2 dB: yes |
| 116 | HH | -21.46 | -22.68 | -1.22 | edge-normal lobe, <= 2 dB: yes |
| 117 | HH | -23.46 | -25.74 | -2.29 | edge-normal lobe, <= 2 dB: **no** |
| 118 | HH | -28.12 | -30.99 | -2.87 | edge-normal lobe, <= 2 dB: **no** |
| 119 | HH | -35.07 | -41.77 | -6.70 | edge-normal lobe, <= 2 dB: **no** |
| 120 | HH | -32.78 | -41.90 | -9.13 | documented |
| 121 | HH | -31.70 | -36.25 | -4.55 | documented |
| 122 | HH | -35.79 | -34.71 | +1.08 | documented |
| 123 | HH | -57.06 | -34.28 | +22.78 | documented |
| 124 | HH | -34.48 | -34.52 | -0.04 | documented |
| 125 | HH | -30.63 | -36.08 | -5.46 | documented |
| 126 | HH | -30.30 | -40.41 | -10.11 | documented |
| 127 | HH | -31.79 | -57.03 | -25.24 | documented |
| 128 | HH | -32.03 | -43.57 | -11.54 | documented |
| 129 | HH | -29.69 | -38.20 | -8.51 | documented |
| 130 | HH | -27.70 | -36.87 | -9.17 | documented |
| 131 | HH | -26.75 | -37.93 | -11.17 | documented |
| 132 | HH | -26.36 | -41.40 | -15.04 | documented |
| 133 | HH | -25.92 | -48.27 | -22.35 | documented |
| 134 | HH | -25.27 | -49.67 | -24.40 | documented |
| 135 | HH | -24.77 | -45.34 | -20.57 | documented |
| 136 | HH | -24.80 | -44.27 | -19.47 | documented |
| 137 | HH | -25.54 | -44.85 | -19.31 | documented |
| 138 | HH | -27.06 | -45.09 | -18.03 | documented |
| 139 | HH | -29.20 | -44.06 | -14.87 | documented |
| 140 | HH | -31.27 | -43.29 | -12.02 | documented |
| 141 | HH | -31.86 | -43.90 | -12.04 | documented |
| 142 | HH | -30.85 | -46.65 | -15.80 | documented |
| 143 | HH | -29.49 | -53.73 | -24.24 | documented |
| 144 | HH | -28.34 | -54.83 | -26.49 | documented |
| 145 | HH | -27.45 | -46.89 | -19.44 | documented |
| 146 | HH | -26.76 | -43.60 | -16.84 | documented |
| 147 | HH | -26.23 | -42.44 | -16.21 | documented |
| 148 | HH | -25.84 | -42.80 | -16.96 | documented |
| 149 | HH | -25.61 | -44.68 | -19.07 | documented |
| 150 | HH | -25.60 | -48.82 | -23.22 | documented |
| 151 | HH | -25.87 | -59.86 | -33.99 | documented |
| 152 | HH | -26.53 | -56.02 | -29.49 | documented |
| 153 | HH | -27.70 | -48.36 | -20.66 | documented |
| 154 | HH | -29.52 | -45.26 | -15.74 | documented |
| 155 | HH | -32.10 | -43.93 | -11.83 | documented |
| 156 | HH | -34.89 | -43.72 | -8.83 | documented |
| 157 | HH | -35.17 | -44.45 | -9.28 | documented |
| 158 | HH | -32.77 | -46.15 | -13.38 | documented |
| 159 | HH | -30.49 | -49.14 | -18.64 | documented |
| 160 | HH | -28.98 | -54.58 | -25.60 | documented |
| 161 | HH | -28.10 | -73.48 | -45.38 | documented |
| 162 | HH | -27.67 | -57.40 | -29.73 | documented |
| 163 | HH | -27.44 | -51.26 | -23.81 | documented |
| 164 | HH | -27.17 | -48.14 | -20.98 | documented |
| 165 | HH | -26.66 | -46.22 | -19.56 | documented |
| 166 | HH | -25.95 | -44.96 | -19.01 | documented |
| 167 | HH | -25.20 | -44.15 | -18.96 | documented |
| 168 | HH | -24.58 | -43.74 | -19.16 | documented |
| 169 | HH | -24.23 | -43.71 | -19.48 | documented |
| 170 | HH | -24.23 | -44.12 | -19.89 | documented |
| 171 | HH | -24.61 | -45.01 | -20.40 | documented |
| 172 | HH | -25.42 | -46.38 | -20.96 | documented |
| 173 | HH | -26.65 | -47.91 | -21.26 | documented |
| 174 | HH | -28.27 | -48.46 | -20.19 | documented |
| 175 | HH | -29.97 | -47.12 | -17.15 | documented |
| 176 | HH | -31.07 | -44.98 | -13.90 | documented |
| 177 | HH | -31.01 | -43.10 | -12.10 | documented |
| 178 | HH | -30.24 | -41.77 | -11.52 | documented |
| 179 | HH | -29.55 | -40.98 | -11.44 | documented |
| 180 | HH | -29.29 | -40.72 | -11.44 | documented |

| 0 | VV | -300.00 | -37.62 | +262.38 | documented |
| 1 | VV | -300.00 | -37.81 | +262.19 | documented |
| 2 | VV | -300.00 | -38.38 | +261.62 | documented |
| 3 | VV | -300.00 | -39.33 | +260.67 | documented |
| 4 | VV | -300.00 | -40.63 | +259.37 | documented |
| 5 | VV | -300.00 | -42.19 | +257.81 | documented |
| 6 | VV | -300.00 | -43.68 | +256.32 | documented |
| 7 | VV | -300.00 | -44.52 | +255.48 | documented |
| 8 | VV | -300.00 | -44.33 | +255.67 | documented |
| 9 | VV | -300.00 | -43.48 | +256.52 | documented |
| 10 | VV | -300.00 | -42.53 | +257.47 | documented |
| 11 | VV | -300.00 | -41.78 | +258.22 | documented |
| 12 | VV | -300.00 | -41.33 | +258.67 | documented |
| 13 | VV | -300.00 | -41.21 | +258.79 | documented |
| 14 | VV | -300.00 | -41.44 | +258.56 | documented |
| 15 | VV | -300.00 | -42.09 | +257.91 | documented |
| 16 | VV | -300.00 | -43.28 | +256.72 | documented |
| 17 | VV | -300.00 | -45.16 | +254.84 | documented |
| 18 | VV | -300.00 | -47.84 | +252.16 | documented |
| 19 | VV | -300.00 | -50.21 | +249.79 | documented |
| 20 | VV | -300.00 | -48.75 | +251.25 | documented |
| 21 | VV | -300.00 | -45.44 | +254.56 | documented |
| 22 | VV | -300.00 | -42.84 | +257.16 | documented |
| 23 | VV | -300.00 | -42.31 | +257.69 | documented |
| 24 | VV | -300.00 | -41.68 | +258.32 | documented |
| 25 | VV | -300.00 | -41.92 | +258.08 | documented |
| 26 | VV | -300.00 | -43.20 | +256.80 | documented |
| 27 | VV | -300.00 | -46.01 | +253.99 | documented |
| 28 | VV | -300.00 | -51.87 | +248.13 | documented |
| 29 | VV | -300.00 | -55.49 | +244.51 | documented |
| 30 | VV | -300.00 | -47.37 | +252.63 | documented |
| 31 | VV | -300.00 | -43.29 | +256.71 | documented |
| 32 | VV | -300.00 | -41.35 | +258.65 | documented |
| 33 | VV | -300.00 | -40.89 | +259.11 | documented |
| 34 | VV | -300.00 | -41.89 | +258.11 | documented |
| 35 | VV | -300.00 | -44.89 | +255.11 | documented |
| 36 | VV | -300.00 | -52.36 | +247.64 | documented |
| 37 | VV | -300.00 | -54.52 | +245.48 | documented |
| 38 | VV | -300.00 | -45.58 | +254.42 | documented |
| 39 | VV | -300.00 | -42.15 | +257.85 | documented |
| 40 | VV | -300.00 | -40.93 | +259.07 | documented |
| 41 | VV | -300.00 | -41.16 | +258.84 | documented |
| 42 | VV | -300.00 | -42.41 | +257.59 | documented |
| 43 | VV | -300.00 | -44.09 | +255.91 | documented |
| 44 | VV | -300.00 | -45.82 | +254.18 | documented |
| 45 | VV | -300.00 | -48.61 | +251.39 | documented |
| 46 | VV | -300.00 | -52.30 | +247.70 | documented |
| 47 | VV | -300.00 | -46.00 | +254.00 | documented |
| 48 | VV | -300.00 | -40.58 | +259.42 | documented |
| 49 | VV | -300.00 | -37.87 | +262.13 | documented |
| 50 | VV | -300.00 | -37.32 | +262.68 | documented |
| 51 | VV | -300.00 | -39.28 | +260.72 | documented |
| 52 | VV | -300.00 | -46.55 | +253.45 | documented |
| 53 | VV | -300.00 | -48.98 | +251.02 | documented |
| 54 | VV | -300.00 | -38.75 | +261.25 | documented |
| 55 | VV | -300.00 | -35.30 | +264.70 | documented |
| 56 | VV | -300.00 | -34.26 | +265.74 | documented |
| 57 | VV | -300.00 | -34.52 | +265.48 | documented |
| 58 | VV | -300.00 | -35.36 | +264.64 | documented |
| 59 | VV | -300.00 | -37.06 | +262.94 | documented |
| 60 | VV | -300.00 | -42.75 | +257.25 | documented |
| 61 | VV | -300.00 | -41.17 | +258.83 | documented |
| 62 | VV | -300.00 | -31.00 | +269.00 | documented |
| 63 | VV | -300.00 | -25.82 | +274.18 | documented |
| 64 | VV | -300.00 | -22.76 | +277.24 | documented |
| 65 | VV | -300.00 | -20.95 | +279.05 | documented |
| 66 | VV | -300.00 | -19.92 | +280.08 | documented |
| 67 | VV | -300.00 | -19.31 | +280.69 | documented |
| 68 | VV | -300.00 | -19.02 | +280.98 | documented |
| 69 | VV | -300.00 | -19.18 | +280.82 | documented |
| 70 | VV | -300.00 | -20.06 | +279.94 | documented |
| 71 | VV | -300.00 | -21.95 | +278.05 | documented |
| 72 | VV | -300.00 | -25.10 | +274.90 | documented |
| 73 | VV | -300.00 | -29.89 | +270.11 | documented |
| 74 | VV | -300.00 | -37.66 | +262.34 | documented |
| 75 | VV | -300.00 | -48.00 | +252.00 | documented |
| 76 | VV | -300.00 | -35.19 | +264.81 | documented |
| 77 | VV | -300.00 | -30.73 | +269.27 | documented |
| 78 | VV | -300.00 | -29.31 | +270.69 | documented |
| 79 | VV | -300.00 | -30.27 | +269.73 | documented |
| 80 | VV | -300.00 | -33.87 | +266.13 | documented |
| 81 | VV | -300.00 | -41.39 | +258.61 | documented |
| 82 | VV | -300.00 | -48.03 | +251.97 | documented |
| 83 | VV | -300.00 | -41.82 | +258.18 | documented |
| 84 | VV | -300.00 | -36.47 | +263.53 | documented |
| 85 | VV | -300.00 | -32.84 | +267.16 | documented |
| 86 | VV | -300.00 | -31.59 | +268.41 | documented |
| 87 | VV | -300.00 | -32.80 | +267.20 | documented |
| 88 | VV | -300.00 | -36.77 | +263.23 | documented |
| 89 | VV | -300.00 | -43.04 | +256.96 | documented |
| 90 | VV | -300.00 | -45.28 | +254.72 | documented |
| 91 | VV | -300.00 | -43.04 | +256.96 | documented |
| 92 | VV | -300.00 | -36.77 | +263.23 | documented |
| 93 | VV | -300.00 | -32.80 | +267.20 | documented |
| 94 | VV | -300.00 | -31.59 | +268.41 | documented |
| 95 | VV | -300.00 | -32.84 | +267.16 | documented |
| 96 | VV | -300.00 | -36.47 | +263.53 | documented |
| 97 | VV | -300.00 | -41.82 | +258.18 | documented |
| 98 | VV | -300.00 | -48.03 | +251.97 | documented |
| 99 | VV | -300.00 | -41.39 | +258.61 | documented |
| 100 | VV | -300.00 | -33.87 | +266.13 | documented |
| 101 | VV | -300.00 | -30.27 | +269.73 | documented |
| 102 | VV | -300.00 | -29.31 | +270.69 | documented |
| 103 | VV | -300.00 | -30.73 | +269.27 | documented |
| 104 | VV | -300.00 | -35.19 | +264.81 | documented |
| 105 | VV | -300.00 | -48.00 | +252.00 | documented |
| 106 | VV | -300.00 | -37.66 | +262.34 | documented |
| 107 | VV | -300.00 | -29.89 | +270.11 | documented |
| 108 | VV | -300.00 | -25.10 | +274.90 | documented |
| 109 | VV | -300.00 | -21.95 | +278.05 | documented |
| 110 | VV | -300.00 | -20.06 | +279.94 | documented |
| 111 | VV | -300.00 | -19.18 | +280.82 | documented |
| 112 | VV | -300.00 | -19.02 | +280.98 | documented |
| 113 | VV | -300.00 | -19.31 | +280.69 | documented |
| 114 | VV | -300.00 | -19.92 | +280.08 | documented |
| 115 | VV | -300.00 | -20.95 | +279.05 | documented |
| 116 | VV | -300.00 | -22.76 | +277.24 | documented |
| 117 | VV | -300.00 | -25.82 | +274.18 | documented |
| 118 | VV | -300.00 | -31.00 | +269.00 | documented |
| 119 | VV | -300.00 | -41.17 | +258.83 | documented |
| 120 | VV | -300.00 | -42.75 | +257.25 | documented |
| 121 | VV | -300.00 | -37.06 | +262.94 | documented |
| 122 | VV | -300.00 | -35.36 | +264.64 | documented |
| 123 | VV | -300.00 | -34.52 | +265.48 | documented |
| 124 | VV | -300.00 | -34.26 | +265.74 | documented |
| 125 | VV | -300.00 | -35.30 | +264.70 | documented |
| 126 | VV | -300.00 | -38.75 | +261.25 | documented |
| 127 | VV | -300.00 | -48.98 | +251.02 | documented |
| 128 | VV | -300.00 | -46.55 | +253.45 | documented |
| 129 | VV | -300.00 | -39.28 | +260.72 | documented |
| 130 | VV | -300.00 | -37.32 | +262.68 | documented |
| 131 | VV | -300.00 | -37.87 | +262.13 | documented |
| 132 | VV | -300.00 | -40.58 | +259.42 | documented |
| 133 | VV | -300.00 | -46.00 | +254.00 | documented |
| 134 | VV | -300.00 | -52.30 | +247.70 | documented |
| 135 | VV | -300.00 | -48.61 | +251.39 | documented |
| 136 | VV | -300.00 | -45.82 | +254.18 | documented |
| 137 | VV | -300.00 | -44.09 | +255.91 | documented |
| 138 | VV | -300.00 | -42.41 | +257.59 | documented |
| 139 | VV | -300.00 | -41.16 | +258.84 | documented |
| 140 | VV | -300.00 | -40.93 | +259.07 | documented |
| 141 | VV | -300.00 | -42.15 | +257.85 | documented |
| 142 | VV | -300.00 | -45.58 | +254.42 | documented |
| 143 | VV | -300.00 | -54.52 | +245.48 | documented |
| 144 | VV | -300.00 | -52.36 | +247.64 | documented |
| 145 | VV | -300.00 | -44.89 | +255.11 | documented |
| 146 | VV | -300.00 | -41.89 | +258.11 | documented |
| 147 | VV | -300.00 | -40.89 | +259.11 | documented |
| 148 | VV | -300.00 | -41.35 | +258.65 | documented |
| 149 | VV | -300.00 | -43.29 | +256.71 | documented |
| 150 | VV | -300.00 | -47.37 | +252.63 | documented |
| 151 | VV | -300.00 | -55.49 | +244.51 | documented |
| 152 | VV | -300.00 | -51.87 | +248.13 | documented |
| 153 | VV | -300.00 | -46.01 | +253.99 | documented |
| 154 | VV | -300.00 | -43.20 | +256.80 | documented |
| 155 | VV | -300.00 | -41.92 | +258.08 | documented |
| 156 | VV | -300.00 | -41.68 | +258.32 | documented |
| 157 | VV | -300.00 | -42.31 | +257.69 | documented |
| 158 | VV | -300.00 | -42.84 | +257.16 | documented |
| 159 | VV | -300.00 | -45.44 | +254.56 | documented |
| 160 | VV | -300.00 | -48.75 | +251.25 | documented |
| 161 | VV | -300.00 | -50.21 | +249.79 | documented |
| 162 | VV | -300.00 | -47.84 | +252.16 | documented |
| 163 | VV | -300.00 | -45.16 | +254.84 | documented |
| 164 | VV | -300.00 | -43.28 | +256.72 | documented |
| 165 | VV | -300.00 | -42.09 | +257.91 | documented |
| 166 | VV | -300.00 | -41.44 | +258.56 | documented |
| 167 | VV | -300.00 | -41.21 | +258.79 | documented |
| 168 | VV | -300.00 | -41.33 | +258.67 | documented |
| 169 | VV | -300.00 | -41.78 | +258.22 | documented |
| 170 | VV | -300.00 | -42.53 | +257.47 | documented |
| 171 | VV | -300.00 | -43.48 | +256.52 | documented |
| 172 | VV | -300.00 | -44.33 | +255.67 | documented |
| 173 | VV | -300.00 | -44.52 | +255.48 | documented |
| 174 | VV | -300.00 | -43.68 | +256.32 | documented |
| 175 | VV | -300.00 | -42.19 | +257.81 | documented |
| 176 | VV | -300.00 | -40.63 | +259.37 | documented |
| 177 | VV | -300.00 | -39.33 | +260.67 | documented |
| 178 | VV | -300.00 | -38.38 | +261.62 | documented |
| 179 | VV | -300.00 | -37.81 | +262.19 | documented |
| 180 | VV | -300.00 | -37.62 | +262.38 | documented |

Diamond C: largest HH gap in the edge-normal lobes 6.86 dB (<= 2: **no**).

## X: plate 0.15 m (5.00 lambda) at 10.000 GHz; method of moments 7701 unknowns (0 s); specular lobe |angle| <= 5.7 deg

Closed forms: normal 4 pi A^2 / lambda^2 = 8.50 dBsm; edge-on, one edge L^2 / pi = -21.45 dBsm (VV: E along the edge in the plate plane; HH = 0 edge-on, E normal to a zero-thickness plate; two edges interfering: 0 to -15.43 dBsm).

| Angle from normal (deg) | Pol | MoM (dBsm) | PO (dBsm) | PO gap (dB) | PO + edges (dBsm) | PO + edges gap (dB) | Criterion |
|---|---|---|---|---|---|---|---|
| 0 | HH | 8.39 | 8.77 | +0.39 | 8.73 | +0.34 | specular, <= 1 dB: yes |
| 5 | HH | -8.62 | -8.49 | +0.14 | -8.41 | +0.21 | specular, <= 1 dB: yes |
| 10 | HH | -8.35 | -9.63 | -1.28 | -9.04 | -0.69 | off, <= 4 dB: yes |
| 15 | HH | -10.64 | -10.23 | +0.42 | -10.20 | +0.44 | off, <= 4 dB: yes |
| 20 | HH | -11.50 | -12.61 | -1.11 | -11.54 | -0.04 | off, <= 4 dB: yes |
| 25 | HH | -18.78 | -17.08 | +1.70 | -16.88 | +1.90 | off, <= 4 dB: yes |
| 30 | HH | -19.41 | -55.23 | -35.82 | -19.54 | -0.13 | off, <= 4 dB: yes |
| 35 | HH | -17.16 | -24.32 | -7.16 | -19.56 | -2.40 | off, <= 4 dB: yes |
| 40 | HH | -19.94 | -19.98 | -0.04 | -18.95 | +0.99 | off, <= 4 dB: yes |
| 45 | HH | -18.09 | -27.33 | -9.24 | -17.95 | +0.13 | off, <= 4 dB: yes |
| 50 | HH | -17.76 | -25.75 | -7.99 | -19.28 | -1.52 | off, <= 4 dB: yes |
| 55 | HH | -26.25 | -25.70 | +0.55 | -23.67 | +2.58 | off, <= 4 dB: yes |
| 60 | HH | -21.90 | -42.01 | -20.11 | -21.72 | +0.18 | off, <= 4 dB: yes |
| 65 | HH | -16.23 | -29.92 | -13.69 | -16.87 | -0.64 | off, <= 4 dB: yes |
| 70 | HH | -15.00 | -30.68 | -15.68 | -16.80 | -1.80 | off, <= 4 dB: yes |
| 75 | HH | -17.72 | -49.24 | -31.52 | -18.85 | -1.13 | grazing, documented |
| 80 | HH | -23.92 | -36.85 | -12.93 | -22.04 | +1.88 | grazing, documented |
| 85 | HH | -35.74 | -42.68 | -6.95 | -21.33 | +14.41 | null, left out |
| 90 | HH | -300.00 | -300.00 | +0.00 | -165.94 | +134.06 | null, left out |

| 0 | VV | 8.39 | 8.77 | +0.39 | 8.73 | +0.34 | specular, <= 1 dB: yes |
| 5 | VV | -8.02 | -8.49 | -0.47 | -8.35 | -0.33 | specular, <= 1 dB: yes |
| 10 | VV | -8.71 | -9.63 | -0.91 | -9.41 | -0.70 | off, <= 4 dB: yes |
| 15 | VV | -10.14 | -10.23 | -0.09 | -9.89 | +0.25 | off, <= 4 dB: yes |
| 20 | VV | -12.73 | -12.61 | +0.12 | -12.00 | +0.73 | off, <= 4 dB: yes |
| 25 | VV | -16.69 | -17.08 | -0.39 | -15.76 | +0.93 | off, <= 4 dB: yes |
| 30 | VV | -22.25 | -55.23 | -32.98 | -21.43 | +0.82 | off, <= 4 dB: yes |
| 35 | VV | -17.75 | -24.32 | -6.57 | -19.99 | -2.24 | off, <= 4 dB: yes |
| 40 | VV | -18.22 | -19.98 | -1.76 | -17.61 | +0.61 | off, <= 4 dB: yes |
| 45 | VV | -20.71 | -27.33 | -6.62 | -20.41 | +0.30 | off, <= 4 dB: yes |
| 50 | VV | -19.46 | -25.75 | -6.29 | -20.26 | -0.80 | off, <= 4 dB: yes |
| 55 | VV | -20.63 | -25.70 | -5.07 | -19.78 | +0.85 | off, <= 4 dB: yes |
| 60 | VV | -21.07 | -42.01 | -20.94 | -23.47 | -2.40 | off, <= 4 dB: yes |
| 65 | VV | -20.43 | -29.92 | -9.49 | -20.67 | -0.24 | off, <= 4 dB: yes |
| 70 | VV | -19.62 | -30.68 | -11.06 | -21.04 | -1.41 | off, <= 4 dB: yes |
| 75 | VV | -22.40 | -49.24 | -26.84 | -22.55 | -0.15 | grazing, documented |
| 80 | VV | -25.14 | -36.85 | -11.70 | -22.05 | +3.10 | grazing, documented |
| 85 | VV | -24.60 | -42.68 | -18.08 | -21.33 | +3.28 | grazing, documented |
| 90 | VV | -24.03 | -300.00 | -275.97 | -21.45 | +2.58 | grazing, documented |

HH: median off-specular gap 0.69 dB (<= 1.5: yes); VV: median off-specular gap 0.80 dB (<= 1.5: yes).

## X: diamond plate, side 0.15 m (5.00 lambda), edges swept 67.5 deg, at 10.000 GHz; method of moments 7701 unknowns (0 s); cut in the plate plane from the nose; edge normals at 67.5 and 112.5 deg, lobe +-5.7 deg

Closed form at an edge normal, one edge, E along it: L^2 / pi = -21.45 dBsm. HH: E in the plate plane (the edge returns); VV: E normal to the plate (vanishes, documented). PO is zero in the plate plane.

| Angle from nose (deg) | Pol | MoM (dBsm) | PO + edges (dBsm) | Gap (dB) | Criterion |
|---|---|---|---|---|---|
| 0 | HH | -33.95 | -47.83 | -13.89 | documented |
| 1 | HH | -34.20 | -48.26 | -14.07 | documented |
| 2 | HH | -34.73 | -49.44 | -14.72 | documented |
| 3 | HH | -34.87 | -50.76 | -15.88 | documented |
| 4 | HH | -34.07 | -50.72 | -16.64 | documented |
| 5 | HH | -32.72 | -49.08 | -16.35 | documented |
| 6 | HH | -31.54 | -47.30 | -15.76 | documented |
| 7 | HH | -30.87 | -46.13 | -15.26 | documented |
| 8 | HH | -30.82 | -45.72 | -14.90 | documented |
| 9 | HH | -31.32 | -46.06 | -14.75 | documented |
| 10 | HH | -32.13 | -47.22 | -15.08 | documented |
| 11 | HH | -32.71 | -49.32 | -16.61 | documented |
| 12 | HH | -32.51 | -52.80 | -20.28 | documented |
| 13 | HH | -31.76 | -58.91 | -27.15 | documented |
| 14 | HH | -31.12 | -66.09 | -34.97 | documented |
| 15 | HH | -31.08 | -57.66 | -26.58 | documented |
| 16 | HH | -31.91 | -53.15 | -21.24 | documented |
| 17 | HH | -33.89 | -50.67 | -16.78 | documented |
| 18 | HH | -37.15 | -49.32 | -12.17 | documented |
| 19 | HH | -39.20 | -48.88 | -9.68 | documented |
| 20 | HH | -36.13 | -49.43 | -13.30 | documented |
| 21 | HH | -32.93 | -51.32 | -18.39 | documented |
| 22 | HH | -31.04 | -55.75 | -24.71 | documented |
| 23 | HH | -30.23 | -73.02 | -42.79 | documented |
| 24 | HH | -30.21 | -57.61 | -27.40 | documented |
| 25 | HH | -30.67 | -51.25 | -20.58 | documented |
| 26 | HH | -31.15 | -48.49 | -17.34 | documented |
| 27 | HH | -31.23 | -47.67 | -16.44 | documented |
| 28 | HH | -31.00 | -48.64 | -17.65 | documented |
| 29 | HH | -30.90 | -52.22 | -21.32 | documented |
| 30 | HH | -31.28 | -64.51 | -33.23 | documented |
| 31 | HH | -32.21 | -56.49 | -24.28 | documented |
| 32 | HH | -33.33 | -49.61 | -16.29 | documented |
| 33 | HH | -33.68 | -47.24 | -13.57 | documented |
| 34 | HH | -32.79 | -47.37 | -14.58 | documented |
| 35 | HH | -31.47 | -50.14 | -18.68 | documented |
| 36 | HH | -30.43 | -57.33 | -26.91 | documented |
| 37 | HH | -29.87 | -55.93 | -26.06 | documented |
| 38 | HH | -29.74 | -50.36 | -20.62 | documented |
| 39 | HH | -29.83 | -48.92 | -19.10 | documented |
| 40 | HH | -29.91 | -49.66 | -19.75 | documented |
| 41 | HH | -29.99 | -49.86 | -19.87 | documented |
| 42 | HH | -30.37 | -48.37 | -18.00 | documented |
| 43 | HH | -31.37 | -48.37 | -17.00 | documented |
| 44 | HH | -32.61 | -52.84 | -20.23 | documented |
| 45 | HH | -32.56 | -55.47 | -22.91 | documented |
| 46 | HH | -31.25 | -45.96 | -14.71 | documented |
| 47 | HH | -30.52 | -42.60 | -12.08 | documented |
| 48 | HH | -31.09 | -42.86 | -11.77 | documented |
| 49 | HH | -32.57 | -47.83 | -15.26 | documented |
| 50 | HH | -33.49 | -60.78 | -27.29 | documented |
| 51 | HH | -33.92 | -45.13 | -11.22 | documented |
| 52 | HH | -36.32 | -41.87 | -5.56 | documented |
| 53 | HH | -44.55 | -41.76 | +2.79 | documented |
| 54 | HH | -43.70 | -42.77 | +0.93 | documented |
| 55 | HH | -38.97 | -44.49 | -5.52 | documented |
| 56 | HH | -41.39 | -51.19 | -9.81 | documented |
| 57 | HH | -38.38 | -45.09 | -6.71 | documented |
| 58 | HH | -32.57 | -37.50 | -4.93 | documented |
| 59 | HH | -31.26 | -34.82 | -3.56 | documented |
| 60 | HH | -34.56 | -35.67 | -1.12 | documented |
| 61 | HH | -44.61 | -42.03 | +2.58 | documented |
| 62 | HH | -37.57 | -45.16 | -7.59 | edge-normal lobe, <= 2 dB: **no** |
| 63 | HH | -37.71 | -33.72 | +3.98 | edge-normal lobe, <= 2 dB: **no** |
| 64 | HH | -31.46 | -28.39 | +3.07 | edge-normal lobe, <= 2 dB: **no** |
| 65 | HH | -24.23 | -24.78 | -0.55 | edge-normal lobe, <= 2 dB: yes |
| 66 | HH | -20.92 | -22.47 | -1.55 | edge-normal lobe, <= 2 dB: yes |
| 67 | HH | -20.40 | -21.43 | -1.03 | edge-normal lobe, <= 2 dB: yes |
| 68 | HH | -22.08 | -21.54 | +0.54 | edge-normal lobe, <= 2 dB: yes |
| 69 | HH | -24.18 | -22.51 | +1.67 | edge-normal lobe, <= 2 dB: yes |
| 70 | HH | -24.21 | -24.16 | +0.05 | edge-normal lobe, <= 2 dB: yes |
| 71 | HH | -25.10 | -26.90 | -1.80 | edge-normal lobe, <= 2 dB: yes |
| 72 | HH | -30.13 | -32.31 | -2.18 | edge-normal lobe, <= 2 dB: **no** |
| 73 | HH | -46.75 | -47.04 | -0.30 | edge-normal lobe, <= 2 dB: yes |
| 74 | HH | -33.87 | -38.14 | -4.27 | documented |
| 75 | HH | -34.04 | -34.93 | -0.89 | documented |
| 76 | HH | -36.14 | -34.78 | +1.37 | documented |
| 77 | HH | -33.18 | -35.49 | -2.31 | documented |
| 78 | HH | -34.67 | -38.74 | -4.07 | documented |
| 79 | HH | -42.26 | -46.22 | -3.96 | documented |
| 80 | HH | -35.53 | -39.78 | -4.25 | documented |
| 81 | HH | -34.96 | -37.53 | -2.57 | documented |
| 82 | HH | -43.15 | -39.08 | +4.07 | documented |
| 83 | HH | -37.74 | -40.44 | -2.71 | documented |
| 84 | HH | -35.72 | -41.80 | -6.07 | documented |
| 85 | HH | -44.28 | -45.46 | -1.18 | documented |
| 86 | HH | -38.43 | -40.54 | -2.11 | documented |
| 87 | HH | -34.51 | -38.27 | -3.76 | documented |
| 88 | HH | -38.40 | -40.57 | -2.17 | documented |
| 89 | HH | -43.16 | -43.79 | -0.63 | documented |
| 90 | HH | -38.41 | -42.88 | -4.46 | documented |
| 91 | HH | -43.16 | -43.79 | -0.63 | documented |
| 92 | HH | -38.40 | -40.57 | -2.17 | documented |
| 93 | HH | -34.51 | -38.27 | -3.76 | documented |
| 94 | HH | -38.43 | -40.54 | -2.11 | documented |
| 95 | HH | -44.28 | -45.46 | -1.18 | documented |
| 96 | HH | -35.72 | -41.80 | -6.07 | documented |
| 97 | HH | -37.74 | -40.44 | -2.71 | documented |
| 98 | HH | -43.15 | -39.08 | +4.07 | documented |
| 99 | HH | -34.96 | -37.53 | -2.57 | documented |
| 100 | HH | -35.53 | -39.78 | -4.25 | documented |
| 101 | HH | -42.26 | -46.22 | -3.96 | documented |
| 102 | HH | -34.67 | -38.74 | -4.07 | documented |
| 103 | HH | -33.18 | -35.49 | -2.31 | documented |
| 104 | HH | -36.14 | -34.78 | +1.37 | documented |
| 105 | HH | -34.04 | -34.93 | -0.89 | documented |
| 106 | HH | -33.87 | -38.14 | -4.27 | documented |
| 107 | HH | -46.75 | -47.04 | -0.30 | edge-normal lobe, <= 2 dB: yes |
| 108 | HH | -30.13 | -32.31 | -2.18 | edge-normal lobe, <= 2 dB: **no** |
| 109 | HH | -25.10 | -26.90 | -1.80 | edge-normal lobe, <= 2 dB: yes |
| 110 | HH | -24.21 | -24.16 | +0.05 | edge-normal lobe, <= 2 dB: yes |
| 111 | HH | -24.18 | -22.51 | +1.67 | edge-normal lobe, <= 2 dB: yes |
| 112 | HH | -22.08 | -21.54 | +0.54 | edge-normal lobe, <= 2 dB: yes |
| 113 | HH | -20.40 | -21.43 | -1.03 | edge-normal lobe, <= 2 dB: yes |
| 114 | HH | -20.92 | -22.47 | -1.55 | edge-normal lobe, <= 2 dB: yes |
| 115 | HH | -24.23 | -24.78 | -0.55 | edge-normal lobe, <= 2 dB: yes |
| 116 | HH | -31.46 | -28.39 | +3.07 | edge-normal lobe, <= 2 dB: **no** |
| 117 | HH | -37.71 | -33.72 | +3.98 | edge-normal lobe, <= 2 dB: **no** |
| 118 | HH | -37.57 | -45.16 | -7.59 | edge-normal lobe, <= 2 dB: **no** |
| 119 | HH | -44.61 | -42.03 | +2.58 | documented |
| 120 | HH | -34.56 | -35.67 | -1.12 | documented |
| 121 | HH | -31.26 | -34.82 | -3.56 | documented |
| 122 | HH | -32.57 | -37.50 | -4.93 | documented |
| 123 | HH | -38.38 | -45.09 | -6.71 | documented |
| 124 | HH | -41.39 | -51.19 | -9.81 | documented |
| 125 | HH | -38.97 | -44.49 | -5.52 | documented |
| 126 | HH | -43.70 | -42.77 | +0.93 | documented |
| 127 | HH | -44.55 | -41.76 | +2.79 | documented |
| 128 | HH | -36.32 | -41.87 | -5.56 | documented |
| 129 | HH | -33.92 | -45.13 | -11.22 | documented |
| 130 | HH | -33.49 | -60.78 | -27.29 | documented |
| 131 | HH | -32.57 | -47.83 | -15.26 | documented |
| 132 | HH | -31.09 | -42.86 | -11.77 | documented |
| 133 | HH | -30.52 | -42.60 | -12.08 | documented |
| 134 | HH | -31.25 | -45.96 | -14.71 | documented |
| 135 | HH | -32.56 | -55.47 | -22.91 | documented |
| 136 | HH | -32.61 | -52.84 | -20.23 | documented |
| 137 | HH | -31.37 | -48.37 | -17.00 | documented |
| 138 | HH | -30.37 | -48.37 | -18.00 | documented |
| 139 | HH | -29.99 | -49.86 | -19.87 | documented |
| 140 | HH | -29.91 | -49.66 | -19.75 | documented |
| 141 | HH | -29.83 | -48.92 | -19.10 | documented |
| 142 | HH | -29.74 | -50.36 | -20.62 | documented |
| 143 | HH | -29.87 | -55.93 | -26.06 | documented |
| 144 | HH | -30.43 | -57.33 | -26.91 | documented |
| 145 | HH | -31.47 | -50.14 | -18.68 | documented |
| 146 | HH | -32.79 | -47.37 | -14.58 | documented |
| 147 | HH | -33.68 | -47.24 | -13.57 | documented |
| 148 | HH | -33.33 | -49.61 | -16.29 | documented |
| 149 | HH | -32.21 | -56.49 | -24.28 | documented |
| 150 | HH | -31.28 | -64.51 | -33.23 | documented |
| 151 | HH | -30.90 | -52.22 | -21.32 | documented |
| 152 | HH | -31.00 | -48.64 | -17.65 | documented |
| 153 | HH | -31.23 | -47.67 | -16.44 | documented |
| 154 | HH | -31.15 | -48.49 | -17.34 | documented |
| 155 | HH | -30.67 | -51.25 | -20.58 | documented |
| 156 | HH | -30.21 | -57.61 | -27.40 | documented |
| 157 | HH | -30.23 | -73.02 | -42.79 | documented |
| 158 | HH | -31.04 | -55.75 | -24.71 | documented |
| 159 | HH | -32.93 | -51.32 | -18.39 | documented |
| 160 | HH | -36.13 | -49.43 | -13.30 | documented |
| 161 | HH | -39.20 | -48.88 | -9.68 | documented |
| 162 | HH | -37.15 | -49.32 | -12.17 | documented |
| 163 | HH | -33.89 | -50.67 | -16.78 | documented |
| 164 | HH | -31.91 | -53.15 | -21.24 | documented |
| 165 | HH | -31.08 | -57.66 | -26.58 | documented |
| 166 | HH | -31.12 | -66.09 | -34.97 | documented |
| 167 | HH | -31.76 | -58.91 | -27.15 | documented |
| 168 | HH | -32.51 | -52.80 | -20.28 | documented |
| 169 | HH | -32.71 | -49.32 | -16.61 | documented |
| 170 | HH | -32.13 | -47.22 | -15.08 | documented |
| 171 | HH | -31.32 | -46.06 | -14.75 | documented |
| 172 | HH | -30.82 | -45.72 | -14.90 | documented |
| 173 | HH | -30.87 | -46.13 | -15.26 | documented |
| 174 | HH | -31.54 | -47.30 | -15.76 | documented |
| 175 | HH | -32.72 | -49.08 | -16.35 | documented |
| 176 | HH | -34.07 | -50.72 | -16.64 | documented |
| 177 | HH | -34.87 | -50.76 | -15.88 | documented |
| 178 | HH | -34.73 | -49.44 | -14.72 | documented |
| 179 | HH | -34.20 | -48.26 | -14.07 | documented |
| 180 | HH | -33.95 | -47.83 | -13.89 | documented |

| 0 | VV | -300.00 | -44.01 | +255.99 | documented |
| 1 | VV | -300.00 | -44.29 | +255.71 | documented |
| 2 | VV | -300.00 | -45.03 | +254.97 | documented |
| 3 | VV | -300.00 | -45.96 | +254.04 | documented |
| 4 | VV | -300.00 | -46.46 | +253.54 | documented |
| 5 | VV | -300.00 | -46.08 | +253.92 | documented |
| 6 | VV | -300.00 | -45.12 | +254.88 | documented |
| 7 | VV | -300.00 | -44.24 | +255.76 | documented |
| 8 | VV | -300.00 | -43.75 | +256.25 | documented |
| 9 | VV | -300.00 | -43.79 | +256.21 | documented |
| 10 | VV | -300.00 | -44.41 | +255.59 | documented |
| 11 | VV | -300.00 | -45.66 | +254.34 | documented |
| 12 | VV | -300.00 | -47.66 | +252.34 | documented |
| 13 | VV | -300.00 | -50.47 | +249.53 | documented |
| 14 | VV | -300.00 | -53.23 | +246.77 | documented |
| 15 | VV | -300.00 | -52.59 | +247.41 | documented |
| 16 | VV | -300.00 | -49.59 | +250.41 | documented |
| 17 | VV | -300.00 | -47.11 | +252.89 | documented |
| 18 | VV | -300.00 | -45.57 | +254.43 | documented |
| 19 | VV | -300.00 | -44.92 | +255.08 | documented |
| 20 | VV | -300.00 | -45.17 | +254.83 | documented |
| 21 | VV | -300.00 | -46.47 | +253.53 | documented |
| 22 | VV | -300.00 | -49.11 | +250.89 | documented |
| 23 | VV | -300.00 | -61.75 | +238.25 | documented |
| 24 | VV | -300.00 | -54.77 | +245.23 | documented |
| 25 | VV | -300.00 | -49.25 | +250.75 | documented |
| 26 | VV | -300.00 | -46.66 | +253.34 | documented |
| 27 | VV | -300.00 | -45.87 | +254.13 | documented |
| 28 | VV | -300.00 | -46.78 | +253.22 | documented |
| 29 | VV | -300.00 | -49.97 | +250.03 | documented |
| 30 | VV | -300.00 | -57.36 | +242.64 | documented |
| 31 | VV | -300.00 | -53.67 | +246.33 | documented |
| 32 | VV | -300.00 | -47.72 | +252.28 | documented |
| 33 | VV | -300.00 | -45.32 | +254.68 | documented |
| 34 | VV | -300.00 | -45.21 | +254.79 | documented |
| 35 | VV | -300.00 | -47.51 | +252.49 | documented |
| 36 | VV | -300.00 | -54.41 | +245.59 | documented |
| 37 | VV | -300.00 | -61.92 | +238.08 | documented |
| 38 | VV | -300.00 | -50.26 | +249.74 | documented |
| 39 | VV | -300.00 | -47.30 | +252.70 | documented |
| 40 | VV | -300.00 | -47.13 | +252.87 | documented |
| 41 | VV | -300.00 | -48.38 | +251.62 | documented |
| 42 | VV | -300.00 | -49.94 | +250.06 | documented |
| 43 | VV | -300.00 | -52.49 | +247.51 | documented |
| 44 | VV | -300.00 | -58.14 | +241.86 | documented |
| 45 | VV | -300.00 | -49.80 | +250.20 | documented |
| 46 | VV | -300.00 | -43.96 | +256.04 | documented |
| 47 | VV | -300.00 | -41.76 | +258.24 | documented |
| 48 | VV | -300.00 | -42.64 | +257.36 | documented |
| 49 | VV | -300.00 | -48.42 | +251.58 | documented |
| 50 | VV | -300.00 | -56.88 | +243.12 | documented |
| 51 | VV | -300.00 | -44.41 | +255.59 | documented |
| 52 | VV | -300.00 | -41.72 | +258.28 | documented |
| 53 | VV | -300.00 | -42.25 | +257.75 | documented |
| 54 | VV | -300.00 | -43.88 | +256.12 | documented |
| 55 | VV | -300.00 | -45.30 | +254.70 | documented |
| 56 | VV | -300.00 | -49.40 | +250.60 | documented |
| 57 | VV | -300.00 | -44.40 | +255.60 | documented |
| 58 | VV | -300.00 | -37.61 | +262.39 | documented |
| 59 | VV | -300.00 | -35.05 | +264.95 | documented |
| 60 | VV | -300.00 | -35.97 | +264.03 | documented |
| 61 | VV | -300.00 | -42.66 | +257.34 | documented |
| 62 | VV | -300.00 | -44.59 | +255.41 | documented |
| 63 | VV | -300.00 | -33.65 | +266.35 | documented |
| 64 | VV | -300.00 | -28.41 | +271.59 | documented |
| 65 | VV | -300.00 | -24.82 | +275.18 | documented |
| 66 | VV | -300.00 | -22.51 | +277.49 | documented |
| 67 | VV | -300.00 | -21.45 | +278.55 | documented |
| 68 | VV | -300.00 | -21.52 | +278.48 | documented |
| 69 | VV | -300.00 | -22.43 | +277.57 | documented |
| 70 | VV | -300.00 | -24.01 | +275.99 | documented |
| 71 | VV | -300.00 | -26.69 | +273.31 | documented |
| 72 | VV | -300.00 | -31.99 | +268.01 | documented |
| 73 | VV | -300.00 | -45.35 | +254.65 | documented |
| 74 | VV | -300.00 | -37.73 | +262.27 | documented |
| 75 | VV | -300.00 | -34.49 | +265.51 | documented |
| 76 | VV | -300.00 | -34.32 | +265.68 | documented |
| 77 | VV | -300.00 | -35.16 | +264.84 | documented |
| 78 | VV | -300.00 | -38.45 | +261.55 | documented |
| 79 | VV | -300.00 | -44.34 | +255.66 | documented |
| 80 | VV | -300.00 | -38.79 | +261.21 | documented |
| 81 | VV | -300.00 | -36.70 | +263.30 | documented |
| 82 | VV | -300.00 | -37.99 | +262.01 | documented |
| 83 | VV | -300.00 | -39.44 | +260.56 | documented |
| 84 | VV | -300.00 | -40.96 | +259.04 | documented |
| 85 | VV | -300.00 | -43.46 | +256.54 | documented |
| 86 | VV | -300.00 | -39.29 | +260.71 | documented |
| 87 | VV | -300.00 | -37.28 | +262.72 | documented |
| 88 | VV | -300.00 | -39.27 | +260.73 | documented |
| 89 | VV | -300.00 | -42.58 | +257.42 | documented |
| 90 | VV | -300.00 | -42.52 | +257.48 | documented |
| 91 | VV | -300.00 | -42.58 | +257.42 | documented |
| 92 | VV | -300.00 | -39.27 | +260.73 | documented |
| 93 | VV | -300.00 | -37.28 | +262.72 | documented |
| 94 | VV | -300.00 | -39.29 | +260.71 | documented |
| 95 | VV | -300.00 | -43.46 | +256.54 | documented |
| 96 | VV | -300.00 | -40.96 | +259.04 | documented |
| 97 | VV | -300.00 | -39.44 | +260.56 | documented |
| 98 | VV | -300.00 | -37.99 | +262.01 | documented |
| 99 | VV | -300.00 | -36.70 | +263.30 | documented |
| 100 | VV | -300.00 | -38.79 | +261.21 | documented |
| 101 | VV | -300.00 | -44.34 | +255.66 | documented |
| 102 | VV | -300.00 | -38.45 | +261.55 | documented |
| 103 | VV | -300.00 | -35.16 | +264.84 | documented |
| 104 | VV | -300.00 | -34.32 | +265.68 | documented |
| 105 | VV | -300.00 | -34.49 | +265.51 | documented |
| 106 | VV | -300.00 | -37.73 | +262.27 | documented |
| 107 | VV | -300.00 | -45.35 | +254.65 | documented |
| 108 | VV | -300.00 | -31.99 | +268.01 | documented |
| 109 | VV | -300.00 | -26.69 | +273.31 | documented |
| 110 | VV | -300.00 | -24.01 | +275.99 | documented |
| 111 | VV | -300.00 | -22.43 | +277.57 | documented |
| 112 | VV | -300.00 | -21.52 | +278.48 | documented |
| 113 | VV | -300.00 | -21.45 | +278.55 | documented |
| 114 | VV | -300.00 | -22.51 | +277.49 | documented |
| 115 | VV | -300.00 | -24.82 | +275.18 | documented |
| 116 | VV | -300.00 | -28.41 | +271.59 | documented |
| 117 | VV | -300.00 | -33.65 | +266.35 | documented |
| 118 | VV | -300.00 | -44.59 | +255.41 | documented |
| 119 | VV | -300.00 | -42.66 | +257.34 | documented |
| 120 | VV | -300.00 | -35.97 | +264.03 | documented |
| 121 | VV | -300.00 | -35.05 | +264.95 | documented |
| 122 | VV | -300.00 | -37.61 | +262.39 | documented |
| 123 | VV | -300.00 | -44.40 | +255.60 | documented |
| 124 | VV | -300.00 | -49.40 | +250.60 | documented |
| 125 | VV | -300.00 | -45.30 | +254.70 | documented |
| 126 | VV | -300.00 | -43.88 | +256.12 | documented |
| 127 | VV | -300.00 | -42.25 | +257.75 | documented |
| 128 | VV | -300.00 | -41.72 | +258.28 | documented |
| 129 | VV | -300.00 | -44.41 | +255.59 | documented |
| 130 | VV | -300.00 | -56.88 | +243.12 | documented |
| 131 | VV | -300.00 | -48.42 | +251.58 | documented |
| 132 | VV | -300.00 | -42.64 | +257.36 | documented |
| 133 | VV | -300.00 | -41.76 | +258.24 | documented |
| 134 | VV | -300.00 | -43.96 | +256.04 | documented |
| 135 | VV | -300.00 | -49.80 | +250.20 | documented |
| 136 | VV | -300.00 | -58.14 | +241.86 | documented |
| 137 | VV | -300.00 | -52.49 | +247.51 | documented |
| 138 | VV | -300.00 | -49.94 | +250.06 | documented |
| 139 | VV | -300.00 | -48.38 | +251.62 | documented |
| 140 | VV | -300.00 | -47.13 | +252.87 | documented |
| 141 | VV | -300.00 | -47.30 | +252.70 | documented |
| 142 | VV | -300.00 | -50.26 | +249.74 | documented |
| 143 | VV | -300.00 | -61.92 | +238.08 | documented |
| 144 | VV | -300.00 | -54.41 | +245.59 | documented |
| 145 | VV | -300.00 | -47.51 | +252.49 | documented |
| 146 | VV | -300.00 | -45.21 | +254.79 | documented |
| 147 | VV | -300.00 | -45.32 | +254.68 | documented |
| 148 | VV | -300.00 | -47.72 | +252.28 | documented |
| 149 | VV | -300.00 | -53.67 | +246.33 | documented |
| 150 | VV | -300.00 | -57.36 | +242.64 | documented |
| 151 | VV | -300.00 | -49.97 | +250.03 | documented |
| 152 | VV | -300.00 | -46.78 | +253.22 | documented |
| 153 | VV | -300.00 | -45.87 | +254.13 | documented |
| 154 | VV | -300.00 | -46.66 | +253.34 | documented |
| 155 | VV | -300.00 | -49.25 | +250.75 | documented |
| 156 | VV | -300.00 | -54.77 | +245.23 | documented |
| 157 | VV | -300.00 | -61.75 | +238.25 | documented |
| 158 | VV | -300.00 | -49.11 | +250.89 | documented |
| 159 | VV | -300.00 | -46.47 | +253.53 | documented |
| 160 | VV | -300.00 | -45.17 | +254.83 | documented |
| 161 | VV | -300.00 | -44.92 | +255.08 | documented |
| 162 | VV | -300.00 | -45.57 | +254.43 | documented |
| 163 | VV | -300.00 | -47.11 | +252.89 | documented |
| 164 | VV | -300.00 | -49.59 | +250.41 | documented |
| 165 | VV | -300.00 | -52.59 | +247.41 | documented |
| 166 | VV | -300.00 | -53.23 | +246.77 | documented |
| 167 | VV | -300.00 | -50.47 | +249.53 | documented |
| 168 | VV | -300.00 | -47.66 | +252.34 | documented |
| 169 | VV | -300.00 | -45.66 | +254.34 | documented |
| 170 | VV | -300.00 | -44.41 | +255.59 | documented |
| 171 | VV | -300.00 | -43.79 | +256.21 | documented |
| 172 | VV | -300.00 | -43.75 | +256.25 | documented |
| 173 | VV | -300.00 | -44.24 | +255.76 | documented |
| 174 | VV | -300.00 | -45.12 | +254.88 | documented |
| 175 | VV | -300.00 | -46.08 | +253.92 | documented |
| 176 | VV | -300.00 | -46.46 | +253.54 | documented |
| 177 | VV | -300.00 | -45.96 | +254.04 | documented |
| 178 | VV | -300.00 | -45.03 | +254.97 | documented |
| 179 | VV | -300.00 | -44.29 | +255.71 | documented |
| 180 | VV | -300.00 | -44.01 | +255.99 | documented |

Diamond X: largest HH gap in the edge-normal lobes 7.59 dB (<= 2: **no**).

## Ku: plate 0.1 m (5.00 lambda) at 15.000 GHz; method of moments 7701 unknowns (0 s); specular lobe |angle| <= 5.7 deg

Closed forms: normal 4 pi A^2 / lambda^2 = 4.98 dBsm; edge-on, one edge L^2 / pi = -24.97 dBsm (VV: E along the edge in the plate plane; HH = 0 edge-on, E normal to a zero-thickness plate; two edges interfering: 0 to -18.95 dBsm).

| Angle from normal (deg) | Pol | MoM (dBsm) | PO (dBsm) | PO gap (dB) | PO + edges (dBsm) | PO + edges gap (dB) | Criterion |
|---|---|---|---|---|---|---|---|
| 0 | HH | 4.87 | 5.25 | +0.39 | 5.21 | +0.34 | specular, <= 1 dB: yes |
| 5 | HH | -12.15 | -12.01 | +0.14 | -11.93 | +0.21 | specular, <= 1 dB: yes |
| 10 | HH | -11.87 | -13.15 | -1.28 | -12.56 | -0.69 | off, <= 4 dB: yes |
| 15 | HH | -14.16 | -13.75 | +0.42 | -13.72 | +0.44 | off, <= 4 dB: yes |
| 20 | HH | -15.02 | -16.13 | -1.11 | -15.06 | -0.04 | off, <= 4 dB: yes |
| 25 | HH | -22.30 | -20.60 | +1.70 | -20.40 | +1.90 | off, <= 4 dB: yes |
| 30 | HH | -22.93 | -58.75 | -35.82 | -23.06 | -0.13 | off, <= 4 dB: yes |
| 35 | HH | -20.68 | -27.84 | -7.16 | -23.08 | -2.40 | off, <= 4 dB: yes |
| 40 | HH | -23.46 | -23.50 | -0.04 | -22.47 | +0.99 | off, <= 4 dB: yes |
| 45 | HH | -21.61 | -30.85 | -9.25 | -21.48 | +0.13 | off, <= 4 dB: yes |
| 50 | HH | -21.28 | -29.27 | -7.99 | -22.80 | -1.52 | off, <= 4 dB: yes |
| 55 | HH | -29.77 | -29.22 | +0.55 | -27.19 | +2.58 | off, <= 4 dB: yes |
| 60 | HH | -25.42 | -45.54 | -20.11 | -25.25 | +0.18 | off, <= 4 dB: yes |
| 65 | HH | -19.75 | -33.45 | -13.69 | -20.39 | -0.64 | off, <= 4 dB: yes |
| 70 | HH | -18.52 | -34.20 | -15.68 | -20.32 | -1.80 | off, <= 4 dB: yes |
| 75 | HH | -21.24 | -52.76 | -31.52 | -22.37 | -1.13 | grazing, documented |
| 80 | HH | -27.44 | -40.37 | -12.93 | -25.56 | +1.88 | grazing, documented |
| 85 | HH | -39.26 | -46.21 | -6.95 | -24.85 | +14.41 | null, left out |
| 90 | HH | -300.00 | -300.00 | +0.00 | -169.47 | +130.53 | null, left out |

| 0 | VV | 4.87 | 5.25 | +0.39 | 5.21 | +0.34 | specular, <= 1 dB: yes |
| 5 | VV | -11.54 | -12.01 | -0.47 | -11.87 | -0.33 | specular, <= 1 dB: yes |
| 10 | VV | -12.23 | -13.15 | -0.91 | -12.93 | -0.70 | off, <= 4 dB: yes |
| 15 | VV | -13.66 | -13.75 | -0.09 | -13.41 | +0.25 | off, <= 4 dB: yes |
| 20 | VV | -16.25 | -16.13 | +0.12 | -15.52 | +0.73 | off, <= 4 dB: yes |
| 25 | VV | -20.21 | -20.60 | -0.39 | -19.28 | +0.93 | off, <= 4 dB: yes |
| 30 | VV | -25.77 | -58.75 | -32.98 | -24.95 | +0.82 | off, <= 4 dB: yes |
| 35 | VV | -21.27 | -27.84 | -6.57 | -23.52 | -2.24 | off, <= 4 dB: yes |
| 40 | VV | -21.74 | -23.50 | -1.76 | -21.13 | +0.61 | off, <= 4 dB: yes |
| 45 | VV | -24.24 | -30.85 | -6.62 | -23.93 | +0.30 | off, <= 4 dB: yes |
| 50 | VV | -22.98 | -29.27 | -6.29 | -23.78 | -0.80 | off, <= 4 dB: yes |
| 55 | VV | -24.15 | -29.22 | -5.07 | -23.30 | +0.85 | off, <= 4 dB: yes |
| 60 | VV | -24.59 | -45.54 | -20.94 | -27.00 | -2.40 | off, <= 4 dB: yes |
| 65 | VV | -23.95 | -33.45 | -9.49 | -24.19 | -0.24 | off, <= 4 dB: yes |
| 70 | VV | -23.14 | -34.20 | -11.06 | -24.56 | -1.41 | off, <= 4 dB: yes |
| 75 | VV | -25.92 | -52.76 | -26.84 | -26.07 | -0.15 | grazing, documented |
| 80 | VV | -28.66 | -40.37 | -11.70 | -25.57 | +3.10 | grazing, documented |
| 85 | VV | -28.12 | -46.21 | -18.08 | -24.85 | +3.28 | grazing, documented |
| 90 | VV | -27.55 | -300.00 | -272.45 | -24.97 | +2.58 | grazing, documented |

HH: median off-specular gap 0.69 dB (<= 1.5: yes); VV: median off-specular gap 0.80 dB (<= 1.5: yes).

## Ku: diamond plate, side 0.1 m (5.00 lambda), edges swept 67.5 deg, at 15.000 GHz; method of moments 7701 unknowns (0 s); cut in the plate plane from the nose; edge normals at 67.5 and 112.5 deg, lobe +-5.7 deg

Closed form at an edge normal, one edge, E along it: L^2 / pi = -24.97 dBsm. HH: E in the plate plane (the edge returns); VV: E normal to the plate (vanishes, documented). PO is zero in the plate plane.

| Angle from nose (deg) | Pol | MoM (dBsm) | PO + edges (dBsm) | Gap (dB) | Criterion |
|---|---|---|---|---|---|
| 0 | HH | -37.47 | -51.36 | -13.89 | documented |
| 1 | HH | -37.72 | -51.78 | -14.07 | documented |
| 2 | HH | -38.25 | -52.96 | -14.72 | documented |
| 3 | HH | -38.39 | -54.28 | -15.88 | documented |
| 4 | HH | -37.59 | -54.24 | -16.64 | documented |
| 5 | HH | -36.24 | -52.60 | -16.35 | documented |
| 6 | HH | -35.06 | -50.82 | -15.76 | documented |
| 7 | HH | -34.40 | -49.65 | -15.26 | documented |
| 8 | HH | -34.34 | -49.24 | -14.90 | documented |
| 9 | HH | -34.84 | -49.59 | -14.75 | documented |
| 10 | HH | -35.65 | -50.74 | -15.08 | documented |
| 11 | HH | -36.23 | -52.85 | -16.61 | documented |
| 12 | HH | -36.04 | -56.32 | -20.28 | documented |
| 13 | HH | -35.28 | -62.43 | -27.15 | documented |
| 14 | HH | -34.64 | -69.61 | -34.97 | documented |
| 15 | HH | -34.60 | -61.18 | -26.58 | documented |
| 16 | HH | -35.44 | -56.67 | -21.24 | documented |
| 17 | HH | -37.41 | -54.19 | -16.78 | documented |
| 18 | HH | -40.67 | -52.84 | -12.17 | documented |
| 19 | HH | -42.72 | -52.40 | -9.68 | documented |
| 20 | HH | -39.65 | -52.95 | -13.30 | documented |
| 21 | HH | -36.45 | -54.84 | -18.39 | documented |
| 22 | HH | -34.57 | -59.28 | -24.71 | documented |
| 23 | HH | -33.75 | -76.54 | -42.79 | documented |
| 24 | HH | -33.73 | -61.13 | -27.40 | documented |
| 25 | HH | -34.19 | -54.77 | -20.58 | documented |
| 26 | HH | -34.67 | -52.01 | -17.34 | documented |
| 27 | HH | -34.76 | -51.19 | -16.44 | documented |
| 28 | HH | -34.52 | -52.17 | -17.65 | documented |
| 29 | HH | -34.42 | -55.74 | -21.32 | documented |
| 30 | HH | -34.80 | -68.03 | -33.23 | documented |
| 31 | HH | -35.73 | -60.01 | -24.28 | documented |
| 32 | HH | -36.85 | -53.13 | -16.29 | documented |
| 33 | HH | -37.20 | -50.77 | -13.57 | documented |
| 34 | HH | -36.31 | -50.89 | -14.58 | documented |
| 35 | HH | -34.99 | -53.66 | -18.68 | documented |
| 36 | HH | -33.95 | -60.85 | -26.91 | documented |
| 37 | HH | -33.39 | -59.45 | -26.06 | documented |
| 38 | HH | -33.26 | -53.88 | -20.62 | documented |
| 39 | HH | -33.35 | -52.45 | -19.10 | documented |
| 40 | HH | -33.44 | -53.18 | -19.75 | documented |
| 41 | HH | -33.51 | -53.38 | -19.87 | documented |
| 42 | HH | -33.89 | -51.89 | -18.00 | documented |
| 43 | HH | -34.89 | -51.89 | -17.00 | documented |
| 44 | HH | -36.13 | -56.36 | -20.23 | documented |
| 45 | HH | -36.08 | -58.99 | -22.91 | documented |
| 46 | HH | -34.77 | -49.48 | -14.71 | documented |
| 47 | HH | -34.04 | -46.12 | -12.08 | documented |
| 48 | HH | -34.62 | -46.38 | -11.77 | documented |
| 49 | HH | -36.09 | -51.36 | -15.26 | documented |
| 50 | HH | -37.01 | -64.30 | -27.29 | documented |
| 51 | HH | -37.44 | -48.66 | -11.22 | documented |
| 52 | HH | -39.84 | -45.40 | -5.56 | documented |
| 53 | HH | -48.07 | -45.29 | +2.79 | documented |
| 54 | HH | -47.22 | -46.29 | +0.93 | documented |
| 55 | HH | -42.50 | -48.02 | -5.52 | documented |
| 56 | HH | -44.91 | -54.72 | -9.81 | documented |
| 57 | HH | -41.90 | -48.61 | -6.71 | documented |
| 58 | HH | -36.09 | -41.02 | -4.93 | documented |
| 59 | HH | -34.78 | -38.35 | -3.56 | documented |
| 60 | HH | -38.08 | -39.19 | -1.12 | documented |
| 61 | HH | -48.13 | -45.55 | +2.58 | documented |
| 62 | HH | -41.09 | -48.68 | -7.59 | edge-normal lobe, <= 2 dB: **no** |
| 63 | HH | -41.23 | -37.25 | +3.98 | edge-normal lobe, <= 2 dB: **no** |
| 64 | HH | -34.99 | -31.91 | +3.07 | edge-normal lobe, <= 2 dB: **no** |
| 65 | HH | -27.75 | -28.30 | -0.55 | edge-normal lobe, <= 2 dB: yes |
| 66 | HH | -24.44 | -25.99 | -1.55 | edge-normal lobe, <= 2 dB: yes |
| 67 | HH | -23.92 | -24.96 | -1.03 | edge-normal lobe, <= 2 dB: yes |
| 68 | HH | -25.61 | -25.06 | +0.54 | edge-normal lobe, <= 2 dB: yes |
| 69 | HH | -27.70 | -26.03 | +1.67 | edge-normal lobe, <= 2 dB: yes |
| 70 | HH | -27.73 | -27.68 | +0.05 | edge-normal lobe, <= 2 dB: yes |
| 71 | HH | -28.62 | -30.43 | -1.80 | edge-normal lobe, <= 2 dB: yes |
| 72 | HH | -33.65 | -35.83 | -2.18 | edge-normal lobe, <= 2 dB: **no** |
| 73 | HH | -50.27 | -50.57 | -0.30 | edge-normal lobe, <= 2 dB: yes |
| 74 | HH | -37.40 | -41.66 | -4.27 | documented |
| 75 | HH | -37.57 | -38.46 | -0.89 | documented |
| 76 | HH | -39.67 | -38.30 | +1.37 | documented |
| 77 | HH | -36.70 | -39.01 | -2.31 | documented |
| 78 | HH | -38.19 | -42.26 | -4.07 | documented |
| 79 | HH | -45.78 | -49.74 | -3.96 | documented |
| 80 | HH | -39.05 | -43.30 | -4.25 | documented |
| 81 | HH | -38.48 | -41.06 | -2.57 | documented |
| 82 | HH | -46.67 | -42.60 | +4.07 | documented |
| 83 | HH | -41.26 | -43.96 | -2.71 | documented |
| 84 | HH | -39.24 | -45.32 | -6.07 | documented |
| 85 | HH | -47.80 | -48.98 | -1.18 | documented |
| 86 | HH | -41.95 | -44.06 | -2.11 | documented |
| 87 | HH | -38.03 | -41.79 | -3.76 | documented |
| 88 | HH | -41.92 | -44.09 | -2.17 | documented |
| 89 | HH | -46.68 | -47.31 | -0.63 | documented |
| 90 | HH | -41.93 | -46.40 | -4.46 | documented |
| 91 | HH | -46.68 | -47.31 | -0.63 | documented |
| 92 | HH | -41.92 | -44.09 | -2.17 | documented |
| 93 | HH | -38.03 | -41.79 | -3.76 | documented |
| 94 | HH | -41.95 | -44.06 | -2.11 | documented |
| 95 | HH | -47.80 | -48.98 | -1.18 | documented |
| 96 | HH | -39.24 | -45.32 | -6.07 | documented |
| 97 | HH | -41.26 | -43.96 | -2.71 | documented |
| 98 | HH | -46.67 | -42.60 | +4.07 | documented |
| 99 | HH | -38.48 | -41.06 | -2.57 | documented |
| 100 | HH | -39.05 | -43.30 | -4.25 | documented |
| 101 | HH | -45.78 | -49.74 | -3.96 | documented |
| 102 | HH | -38.19 | -42.26 | -4.07 | documented |
| 103 | HH | -36.70 | -39.01 | -2.31 | documented |
| 104 | HH | -39.67 | -38.30 | +1.37 | documented |
| 105 | HH | -37.57 | -38.46 | -0.89 | documented |
| 106 | HH | -37.40 | -41.66 | -4.27 | documented |
| 107 | HH | -50.27 | -50.57 | -0.30 | edge-normal lobe, <= 2 dB: yes |
| 108 | HH | -33.65 | -35.83 | -2.18 | edge-normal lobe, <= 2 dB: **no** |
| 109 | HH | -28.62 | -30.43 | -1.80 | edge-normal lobe, <= 2 dB: yes |
| 110 | HH | -27.73 | -27.68 | +0.05 | edge-normal lobe, <= 2 dB: yes |
| 111 | HH | -27.70 | -26.03 | +1.67 | edge-normal lobe, <= 2 dB: yes |
| 112 | HH | -25.61 | -25.06 | +0.54 | edge-normal lobe, <= 2 dB: yes |
| 113 | HH | -23.92 | -24.96 | -1.03 | edge-normal lobe, <= 2 dB: yes |
| 114 | HH | -24.44 | -25.99 | -1.55 | edge-normal lobe, <= 2 dB: yes |
| 115 | HH | -27.75 | -28.30 | -0.55 | edge-normal lobe, <= 2 dB: yes |
| 116 | HH | -34.99 | -31.91 | +3.07 | edge-normal lobe, <= 2 dB: **no** |
| 117 | HH | -41.23 | -37.25 | +3.98 | edge-normal lobe, <= 2 dB: **no** |
| 118 | HH | -41.09 | -48.68 | -7.59 | edge-normal lobe, <= 2 dB: **no** |
| 119 | HH | -48.13 | -45.55 | +2.58 | documented |
| 120 | HH | -38.08 | -39.19 | -1.12 | documented |
| 121 | HH | -34.78 | -38.35 | -3.56 | documented |
| 122 | HH | -36.09 | -41.02 | -4.93 | documented |
| 123 | HH | -41.90 | -48.61 | -6.71 | documented |
| 124 | HH | -44.91 | -54.72 | -9.81 | documented |
| 125 | HH | -42.50 | -48.02 | -5.52 | documented |
| 126 | HH | -47.22 | -46.29 | +0.93 | documented |
| 127 | HH | -48.07 | -45.29 | +2.79 | documented |
| 128 | HH | -39.84 | -45.40 | -5.56 | documented |
| 129 | HH | -37.44 | -48.66 | -11.22 | documented |
| 130 | HH | -37.01 | -64.30 | -27.29 | documented |
| 131 | HH | -36.09 | -51.36 | -15.26 | documented |
| 132 | HH | -34.62 | -46.38 | -11.77 | documented |
| 133 | HH | -34.04 | -46.12 | -12.08 | documented |
| 134 | HH | -34.77 | -49.48 | -14.71 | documented |
| 135 | HH | -36.08 | -58.99 | -22.91 | documented |
| 136 | HH | -36.13 | -56.36 | -20.23 | documented |
| 137 | HH | -34.89 | -51.89 | -17.00 | documented |
| 138 | HH | -33.89 | -51.89 | -18.00 | documented |
| 139 | HH | -33.51 | -53.38 | -19.87 | documented |
| 140 | HH | -33.44 | -53.18 | -19.75 | documented |
| 141 | HH | -33.35 | -52.45 | -19.10 | documented |
| 142 | HH | -33.26 | -53.88 | -20.62 | documented |
| 143 | HH | -33.39 | -59.45 | -26.06 | documented |
| 144 | HH | -33.95 | -60.85 | -26.91 | documented |
| 145 | HH | -34.99 | -53.66 | -18.68 | documented |
| 146 | HH | -36.31 | -50.89 | -14.58 | documented |
| 147 | HH | -37.20 | -50.77 | -13.57 | documented |
| 148 | HH | -36.85 | -53.13 | -16.29 | documented |
| 149 | HH | -35.73 | -60.01 | -24.28 | documented |
| 150 | HH | -34.80 | -68.03 | -33.23 | documented |
| 151 | HH | -34.42 | -55.74 | -21.32 | documented |
| 152 | HH | -34.52 | -52.17 | -17.65 | documented |
| 153 | HH | -34.76 | -51.19 | -16.44 | documented |
| 154 | HH | -34.67 | -52.01 | -17.34 | documented |
| 155 | HH | -34.19 | -54.77 | -20.58 | documented |
| 156 | HH | -33.73 | -61.13 | -27.40 | documented |
| 157 | HH | -33.75 | -76.54 | -42.79 | documented |
| 158 | HH | -34.57 | -59.28 | -24.71 | documented |
| 159 | HH | -36.45 | -54.84 | -18.39 | documented |
| 160 | HH | -39.65 | -52.95 | -13.30 | documented |
| 161 | HH | -42.72 | -52.40 | -9.68 | documented |
| 162 | HH | -40.67 | -52.84 | -12.17 | documented |
| 163 | HH | -37.41 | -54.19 | -16.78 | documented |
| 164 | HH | -35.44 | -56.67 | -21.24 | documented |
| 165 | HH | -34.60 | -61.18 | -26.58 | documented |
| 166 | HH | -34.64 | -69.61 | -34.97 | documented |
| 167 | HH | -35.28 | -62.43 | -27.15 | documented |
| 168 | HH | -36.04 | -56.32 | -20.28 | documented |
| 169 | HH | -36.23 | -52.85 | -16.61 | documented |
| 170 | HH | -35.65 | -50.74 | -15.08 | documented |
| 171 | HH | -34.84 | -49.59 | -14.75 | documented |
| 172 | HH | -34.34 | -49.24 | -14.90 | documented |
| 173 | HH | -34.40 | -49.65 | -15.26 | documented |
| 174 | HH | -35.06 | -50.82 | -15.76 | documented |
| 175 | HH | -36.24 | -52.60 | -16.35 | documented |
| 176 | HH | -37.59 | -54.24 | -16.64 | documented |
| 177 | HH | -38.39 | -54.28 | -15.88 | documented |
| 178 | HH | -38.25 | -52.96 | -14.72 | documented |
| 179 | HH | -37.72 | -51.78 | -14.07 | documented |
| 180 | HH | -37.47 | -51.36 | -13.89 | documented |

| 0 | VV | -300.00 | -47.54 | +252.46 | documented |
| 1 | VV | -300.00 | -47.81 | +252.19 | documented |
| 2 | VV | -300.00 | -48.55 | +251.45 | documented |
| 3 | VV | -300.00 | -49.48 | +250.52 | documented |
| 4 | VV | -300.00 | -49.99 | +250.01 | documented |
| 5 | VV | -300.00 | -49.60 | +250.40 | documented |
| 6 | VV | -300.00 | -48.65 | +251.35 | documented |
| 7 | VV | -300.00 | -47.76 | +252.24 | documented |
| 8 | VV | -300.00 | -47.27 | +252.73 | documented |
| 9 | VV | -300.00 | -47.31 | +252.69 | documented |
| 10 | VV | -300.00 | -47.93 | +252.07 | documented |
| 11 | VV | -300.00 | -49.19 | +250.81 | documented |
| 12 | VV | -300.00 | -51.18 | +248.82 | documented |
| 13 | VV | -300.00 | -53.99 | +246.01 | documented |
| 14 | VV | -300.00 | -56.76 | +243.24 | documented |
| 15 | VV | -300.00 | -56.12 | +243.88 | documented |
| 16 | VV | -300.00 | -53.11 | +246.89 | documented |
| 17 | VV | -300.00 | -50.64 | +249.36 | documented |
| 18 | VV | -300.00 | -49.10 | +250.90 | documented |
| 19 | VV | -300.00 | -48.44 | +251.56 | documented |
| 20 | VV | -300.00 | -48.69 | +251.31 | documented |
| 21 | VV | -300.00 | -49.99 | +250.01 | documented |
| 22 | VV | -300.00 | -52.63 | +247.37 | documented |
| 23 | VV | -300.00 | -65.28 | +234.72 | documented |
| 24 | VV | -300.00 | -58.29 | +241.71 | documented |
| 25 | VV | -300.00 | -52.77 | +247.23 | documented |
| 26 | VV | -300.00 | -50.18 | +249.82 | documented |
| 27 | VV | -300.00 | -49.39 | +250.61 | documented |
| 28 | VV | -300.00 | -50.30 | +249.70 | documented |
| 29 | VV | -300.00 | -53.49 | +246.51 | documented |
| 30 | VV | -300.00 | -60.89 | +239.11 | documented |
| 31 | VV | -300.00 | -57.19 | +242.81 | documented |
| 32 | VV | -300.00 | -51.24 | +248.76 | documented |
| 33 | VV | -300.00 | -48.84 | +251.16 | documented |
| 34 | VV | -300.00 | -48.74 | +251.26 | documented |
| 35 | VV | -300.00 | -51.04 | +248.96 | documented |
| 36 | VV | -300.00 | -57.93 | +242.07 | documented |
| 37 | VV | -300.00 | -65.44 | +234.56 | documented |
| 38 | VV | -300.00 | -53.78 | +246.22 | documented |
| 39 | VV | -300.00 | -50.82 | +249.18 | documented |
| 40 | VV | -300.00 | -50.65 | +249.35 | documented |
| 41 | VV | -300.00 | -51.91 | +248.09 | documented |
| 42 | VV | -300.00 | -53.46 | +246.54 | documented |
| 43 | VV | -300.00 | -56.01 | +243.99 | documented |
| 44 | VV | -300.00 | -61.66 | +238.34 | documented |
| 45 | VV | -300.00 | -53.32 | +246.68 | documented |
| 46 | VV | -300.00 | -47.48 | +252.52 | documented |
| 47 | VV | -300.00 | -45.29 | +254.71 | documented |
| 48 | VV | -300.00 | -46.16 | +253.84 | documented |
| 49 | VV | -300.00 | -51.94 | +248.06 | documented |
| 50 | VV | -300.00 | -60.41 | +239.59 | documented |
| 51 | VV | -300.00 | -47.93 | +252.07 | documented |
| 52 | VV | -300.00 | -45.24 | +254.76 | documented |
| 53 | VV | -300.00 | -45.77 | +254.23 | documented |
| 54 | VV | -300.00 | -47.40 | +252.60 | documented |
| 55 | VV | -300.00 | -48.82 | +251.18 | documented |
| 56 | VV | -300.00 | -52.93 | +247.07 | documented |
| 57 | VV | -300.00 | -47.92 | +252.08 | documented |
| 58 | VV | -300.00 | -41.13 | +258.87 | documented |
| 59 | VV | -300.00 | -38.57 | +261.43 | documented |
| 60 | VV | -300.00 | -39.50 | +260.50 | documented |
| 61 | VV | -300.00 | -46.18 | +253.82 | documented |
| 62 | VV | -300.00 | -48.11 | +251.89 | documented |
| 63 | VV | -300.00 | -37.17 | +262.83 | documented |
| 64 | VV | -300.00 | -31.93 | +268.07 | documented |
| 65 | VV | -300.00 | -28.34 | +271.66 | documented |
| 66 | VV | -300.00 | -26.03 | +273.97 | documented |
| 67 | VV | -300.00 | -24.97 | +275.03 | documented |
| 68 | VV | -300.00 | -25.04 | +274.96 | documented |
| 69 | VV | -300.00 | -25.95 | +274.05 | documented |
| 70 | VV | -300.00 | -27.53 | +272.47 | documented |
| 71 | VV | -300.00 | -30.21 | +269.79 | documented |
| 72 | VV | -300.00 | -35.52 | +264.48 | documented |
| 73 | VV | -300.00 | -48.87 | +251.13 | documented |
| 74 | VV | -300.00 | -41.25 | +258.75 | documented |
| 75 | VV | -300.00 | -38.01 | +261.99 | documented |
| 76 | VV | -300.00 | -37.84 | +262.16 | documented |
| 77 | VV | -300.00 | -38.68 | +261.32 | documented |
| 78 | VV | -300.00 | -41.97 | +258.03 | documented |
| 79 | VV | -300.00 | -47.86 | +252.14 | documented |
| 80 | VV | -300.00 | -42.31 | +257.69 | documented |
| 81 | VV | -300.00 | -40.22 | +259.78 | documented |
| 82 | VV | -300.00 | -41.51 | +258.49 | documented |
| 83 | VV | -300.00 | -42.96 | +257.04 | documented |
| 84 | VV | -300.00 | -44.49 | +255.51 | documented |
| 85 | VV | -300.00 | -46.98 | +253.02 | documented |
| 86 | VV | -300.00 | -42.81 | +257.19 | documented |
| 87 | VV | -300.00 | -40.81 | +259.19 | documented |
| 88 | VV | -300.00 | -42.79 | +257.21 | documented |
| 89 | VV | -300.00 | -46.10 | +253.90 | documented |
| 90 | VV | -300.00 | -46.04 | +253.96 | documented |
| 91 | VV | -300.00 | -46.10 | +253.90 | documented |
| 92 | VV | -300.00 | -42.79 | +257.21 | documented |
| 93 | VV | -300.00 | -40.81 | +259.19 | documented |
| 94 | VV | -300.00 | -42.81 | +257.19 | documented |
| 95 | VV | -300.00 | -46.98 | +253.02 | documented |
| 96 | VV | -300.00 | -44.49 | +255.51 | documented |
| 97 | VV | -300.00 | -42.96 | +257.04 | documented |
| 98 | VV | -300.00 | -41.51 | +258.49 | documented |
| 99 | VV | -300.00 | -40.22 | +259.78 | documented |
| 100 | VV | -300.00 | -42.31 | +257.69 | documented |
| 101 | VV | -300.00 | -47.86 | +252.14 | documented |
| 102 | VV | -300.00 | -41.97 | +258.03 | documented |
| 103 | VV | -300.00 | -38.68 | +261.32 | documented |
| 104 | VV | -300.00 | -37.84 | +262.16 | documented |
| 105 | VV | -300.00 | -38.01 | +261.99 | documented |
| 106 | VV | -300.00 | -41.25 | +258.75 | documented |
| 107 | VV | -300.00 | -48.87 | +251.13 | documented |
| 108 | VV | -300.00 | -35.52 | +264.48 | documented |
| 109 | VV | -300.00 | -30.21 | +269.79 | documented |
| 110 | VV | -300.00 | -27.53 | +272.47 | documented |
| 111 | VV | -300.00 | -25.95 | +274.05 | documented |
| 112 | VV | -300.00 | -25.04 | +274.96 | documented |
| 113 | VV | -300.00 | -24.97 | +275.03 | documented |
| 114 | VV | -300.00 | -26.03 | +273.97 | documented |
| 115 | VV | -300.00 | -28.34 | +271.66 | documented |
| 116 | VV | -300.00 | -31.93 | +268.07 | documented |
| 117 | VV | -300.00 | -37.17 | +262.83 | documented |
| 118 | VV | -300.00 | -48.11 | +251.89 | documented |
| 119 | VV | -300.00 | -46.18 | +253.82 | documented |
| 120 | VV | -300.00 | -39.50 | +260.50 | documented |
| 121 | VV | -300.00 | -38.57 | +261.43 | documented |
| 122 | VV | -300.00 | -41.13 | +258.87 | documented |
| 123 | VV | -300.00 | -47.92 | +252.08 | documented |
| 124 | VV | -300.00 | -52.93 | +247.07 | documented |
| 125 | VV | -300.00 | -48.82 | +251.18 | documented |
| 126 | VV | -300.00 | -47.40 | +252.60 | documented |
| 127 | VV | -300.00 | -45.77 | +254.23 | documented |
| 128 | VV | -300.00 | -45.24 | +254.76 | documented |
| 129 | VV | -300.00 | -47.93 | +252.07 | documented |
| 130 | VV | -300.00 | -60.41 | +239.59 | documented |
| 131 | VV | -300.00 | -51.94 | +248.06 | documented |
| 132 | VV | -300.00 | -46.16 | +253.84 | documented |
| 133 | VV | -300.00 | -45.29 | +254.71 | documented |
| 134 | VV | -300.00 | -47.48 | +252.52 | documented |
| 135 | VV | -300.00 | -53.32 | +246.68 | documented |
| 136 | VV | -300.00 | -61.66 | +238.34 | documented |
| 137 | VV | -300.00 | -56.01 | +243.99 | documented |
| 138 | VV | -300.00 | -53.46 | +246.54 | documented |
| 139 | VV | -300.00 | -51.91 | +248.09 | documented |
| 140 | VV | -300.00 | -50.65 | +249.35 | documented |
| 141 | VV | -300.00 | -50.82 | +249.18 | documented |
| 142 | VV | -300.00 | -53.78 | +246.22 | documented |
| 143 | VV | -300.00 | -65.44 | +234.56 | documented |
| 144 | VV | -300.00 | -57.93 | +242.07 | documented |
| 145 | VV | -300.00 | -51.04 | +248.96 | documented |
| 146 | VV | -300.00 | -48.74 | +251.26 | documented |
| 147 | VV | -300.00 | -48.84 | +251.16 | documented |
| 148 | VV | -300.00 | -51.24 | +248.76 | documented |
| 149 | VV | -300.00 | -57.19 | +242.81 | documented |
| 150 | VV | -300.00 | -60.89 | +239.11 | documented |
| 151 | VV | -300.00 | -53.49 | +246.51 | documented |
| 152 | VV | -300.00 | -50.30 | +249.70 | documented |
| 153 | VV | -300.00 | -49.39 | +250.61 | documented |
| 154 | VV | -300.00 | -50.18 | +249.82 | documented |
| 155 | VV | -300.00 | -52.77 | +247.23 | documented |
| 156 | VV | -300.00 | -58.29 | +241.71 | documented |
| 157 | VV | -300.00 | -65.28 | +234.72 | documented |
| 158 | VV | -300.00 | -52.63 | +247.37 | documented |
| 159 | VV | -300.00 | -49.99 | +250.01 | documented |
| 160 | VV | -300.00 | -48.69 | +251.31 | documented |
| 161 | VV | -300.00 | -48.44 | +251.56 | documented |
| 162 | VV | -300.00 | -49.10 | +250.90 | documented |
| 163 | VV | -300.00 | -50.64 | +249.36 | documented |
| 164 | VV | -300.00 | -53.11 | +246.89 | documented |
| 165 | VV | -300.00 | -56.12 | +243.88 | documented |
| 166 | VV | -300.00 | -56.76 | +243.24 | documented |
| 167 | VV | -300.00 | -53.99 | +246.01 | documented |
| 168 | VV | -300.00 | -51.18 | +248.82 | documented |
| 169 | VV | -300.00 | -49.19 | +250.81 | documented |
| 170 | VV | -300.00 | -47.93 | +252.07 | documented |
| 171 | VV | -300.00 | -47.31 | +252.69 | documented |
| 172 | VV | -300.00 | -47.27 | +252.73 | documented |
| 173 | VV | -300.00 | -47.76 | +252.24 | documented |
| 174 | VV | -300.00 | -48.65 | +251.35 | documented |
| 175 | VV | -300.00 | -49.60 | +250.40 | documented |
| 176 | VV | -300.00 | -49.99 | +250.01 | documented |
| 177 | VV | -300.00 | -49.48 | +250.52 | documented |
| 178 | VV | -300.00 | -48.55 | +251.45 | documented |
| 179 | VV | -300.00 | -47.81 | +252.19 | documented |
| 180 | VV | -300.00 | -47.54 | +252.46 | documented |

Diamond Ku: largest HH gap in the edge-normal lobes 7.59 dB (<= 2: **no**).

All criteria met: **no**.
