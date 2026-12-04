# FR: edge cross-polarisation split by material class (point 8b)

Grid of the 1 deg extract (`data/FR_S2_S3_1deg.npz`, 65160 directions), band centre, first-order edge fringe recomputed class by class (cuda:0); classes = the groups of the S3 report (ser.materials.edge_groups), each weighted by its w at the band centre; double diffraction left out (it stays in S3). Medians solid-angle weighted, dBsm (sigma = 4 pi |S|^2). 'Dominant' = more than 50 % of the HV power of the weighted classes (incoherent shares); 'without' = S3 - w_c S_c.

## S, 3.000 GHz (30445 pieces, 12 classes, 25 s)

### Consistency with the stored S3

| Pol | max |sum - stored| / max |stored| | median |sum - stored| / |stored| | median sum | median stored |
|---|---|---|---|---|
| HH | 3.6e-01 | 4.6e-02 | -22.4 | -22.4 |
| VV | 2.9e-01 | 4.2e-02 | -21.7 | -21.7 |
| HV | 2.2e-01 | 3.6e-02 | -25.7 | -25.7 |

### Symmetry check (--sym): 16068 representative directions computed, the other 49092 by the symmetries, as S3

| Pol | expanded vs stored: max / max | expanded vs stored: median | expanded vs direct: max / max | expanded vs direct: median | share |expanded / direct| off by > 1 dB |
|---|---|---|---|---|---|
| HH | 4.3e-08 | 2.2e-08 | 3.6e-01 | 4.6e-02 | 30.6 % |
| VV | 3.8e-08 | 2.2e-08 | 2.9e-01 | 4.2e-02 | 28.7 % |
| HV | 5.0e-08 | 2.2e-08 | 2.2e-01 | 3.6e-02 | 29.5 % |

Effect on the S3 total (S2 + edges + double diffraction), edges by the symmetries (as stored) vs edges computed in every direction; |change| = |20 log10(|S3 sym| / |S3 direct|)|, shares and quantiles solid-angle weighted:

| Pol | median S3 sym | median S3 direct | median |change| (dB) | 95 % |change| | max |change| | > 1 dB | > 3 dB | > 1 dB where S3 direct >= its median |
|---|---|---|---|---|---|---|---|---|
| HH | -11.2 | -11.2 | 0.04 | 1.43 | 32.1 | 8.8 % | 1.1 % | 1.9 % |
| VV | -10.8 | -10.8 | 0.04 | 1.33 | 28.3 | 8.1 % | 1.2 % | 1.2 % |
| HV | -22.8 | -22.8 | 0.09 | 3.89 | 28.6 | 23.2 % | 7.3 % | 12.2 % |

S2 HV median -26.8, S3 HV median -22.8 (+4.1 dB), first-order edges HV median -25.7 dBsm.

### Per class

| Class | Length (m) | |w|^2 (dB) | HH med | VV med | HV med | HV dominant | S3 HV med without | change of the S3 HV med | |change| > 1 dB |
|---|---|---|---|---|---|---|---|---|---|
| ram_generic (open sheet edge); ram_generic / ram_generic | 75.991 | -8.61 | -23.3 | -22.1 | -26.0 | 75.2 % | -24.6 | -1.84 | 82.3 % |
| carbon_carbon (open sheet edge); carbon_carbon / carbon_carbon | 10.499 | -0.04 | -28.8 | -27.6 | -31.6 | 14.1 % | -23.3 | -0.52 | 65.9 % |
| generic_metal / gfrp | 4.765 | -6.31 | -43.5 | -39.5 | -44.8 | 0.0 % | -22.8 | -0.04 | 17.7 % |
| gfrp (open sheet edge); gfrp / gfrp | 79.481 | -26.97 | -43.6 | -42.4 | -46.6 | 0.1 % | -22.8 | -0.07 | 16.7 % |
| carbon_carbon / generic_metal | 1.497 | -0.02 | -46.5 | -46.7 | -56.5 | 0.0 % | -22.7 | +0.08 | 9.6 % |
| gfrp / ram_generic | 1.582 | -15.70 | -55.2 | -52.2 | -57.2 | 0.0 % | -22.8 | +0.02 | 1.0 % |
| c_sic / c_sic | 0.789 | -0.07 | -52.7 | -53.7 | -58.6 | 0.2 % | -22.9 | -0.11 | 14.5 % |
| generic_metal / ram_generic | 0.126 | -3.45 | -78.8 | -79.0 | -111.6 | 0.0 % | -22.8 | +0.01 | 0.4 % |
| cfrp / ram_generic | 0.859 | -3.47 | -73.9 | -86.0 | -121.0 | 0.0 % | -22.8 | -0.02 | 3.6 % |
| gfrp / ir_mirror | 0.262 | -6.36 | -300.0 | -300.0 | -300.0 | 0.0 % | -22.8 | +0.00 | 0.3 % |
| gold_canopy (open sheet edge) | 0.212 | -0.90 | -300.0 | -300.0 | -300.0 | 0.0 % | -22.8 | +0.00 | 0.0 % |
| ir_mirror / ir_mirror | 0.915 | -0.05 | -300.0 | -300.0 | -300.0 | 0.0 % | -22.8 | -0.01 | 12.0 % |

## C, 6.000 GHz (30477 pieces, 12 classes, 25 s)

### Consistency with the stored S3

| Pol | max |sum - stored| / max |stored| | median |sum - stored| / |stored| | median sum | median stored |
|---|---|---|---|---|
| HH | 4.8e-01 | 4.5e-02 | -26.8 | -26.8 |
| VV | 4.7e-01 | 4.3e-02 | -25.6 | -25.6 |
| HV | 4.4e-01 | 4.0e-02 | -30.4 | -30.4 |

### Symmetry check (--sym): 16068 representative directions computed, the other 49092 by the symmetries, as S3

| Pol | expanded vs stored: max / max | expanded vs stored: median | expanded vs direct: max / max | expanded vs direct: median | share |expanded / direct| off by > 1 dB |
|---|---|---|---|---|---|
| HH | 3.9e-08 | 2.2e-08 | 4.8e-01 | 4.5e-02 | 31.4 % |
| VV | 4.3e-08 | 2.2e-08 | 4.6e-01 | 4.3e-02 | 30.4 % |
| HV | 4.1e-08 | 2.2e-08 | 4.4e-01 | 4.0e-02 | 31.1 % |

Effect on the S3 total (S2 + edges + double diffraction), edges by the symmetries (as stored) vs edges computed in every direction; |change| = |20 log10(|S3 sym| / |S3 direct|)|, shares and quantiles solid-angle weighted:

| Pol | median S3 sym | median S3 direct | median |change| (dB) | 95 % |change| | max |change| | > 1 dB | > 3 dB | > 1 dB where S3 direct >= its median |
|---|---|---|---|---|---|---|---|---|
| HH | -11.3 | -11.3 | 0.03 | 0.94 | 22.2 | 4.5 % | 0.6 % | 0.9 % |
| VV | -11.2 | -11.2 | 0.02 | 0.97 | 18.5 | 4.7 % | 0.7 % | 1.2 % |
| HV | -24.9 | -24.9 | 0.07 | 3.43 | 29.2 | 20.5 % | 6.1 % | 9.5 % |

S2 HV median -26.0, S3 HV median -24.9 (+1.1 dB), first-order edges HV median -30.4 dBsm.

### Per class

| Class | Length (m) | |w|^2 (dB) | HH med | VV med | HV med | HV dominant | S3 HV med without | change of the S3 HV med | |change| > 1 dB |
|---|---|---|---|---|---|---|---|---|---|
| ram_generic (open sheet edge); ram_generic / ram_generic | 75.991 | -10.74 | -29.7 | -28.7 | -32.5 | 44.4 % | -25.1 | -0.25 | 67.4 % |
| carbon_carbon (open sheet edge); carbon_carbon / carbon_carbon | 10.499 | -0.05 | -32.1 | -30.7 | -35.0 | 22.6 % | -25.3 | -0.41 | 58.9 % |
| gfrp (open sheet edge); gfrp / gfrp | 79.481 | -16.61 | -39.6 | -38.2 | -42.7 | 6.9 % | -25.0 | -0.10 | 34.5 % |
| generic_metal / gfrp | 4.765 | -6.22 | -46.3 | -41.9 | -47.5 | 0.2 % | -24.9 | +0.00 | 16.4 % |
| carbon_carbon / generic_metal | 1.497 | -0.03 | -44.6 | -43.2 | -56.1 | 0.0 % | -24.8 | +0.05 | 13.5 % |
| c_sic / c_sic | 0.789 | -0.10 | -53.1 | -54.7 | -60.2 | 0.4 % | -24.9 | -0.02 | 11.1 % |
| gfrp / ram_generic | 1.582 | -17.95 | -61.1 | -57.9 | -62.7 | 0.0 % | -24.8 | +0.01 | 0.5 % |
| generic_metal / ram_generic | 0.126 | -3.87 | -79.0 | -78.8 | -115.3 | 0.0 % | -24.9 | +0.01 | 0.3 % |
| cfrp / ram_generic | 0.859 | -3.90 | -78.7 | -87.8 | -125.7 | 0.0 % | -24.8 | +0.06 | 3.9 % |
| gfrp / ir_mirror | 0.262 | -6.27 | -300.0 | -300.0 | -300.0 | 0.0 % | -24.9 | +0.00 | 0.5 % |
| gold_canopy (open sheet edge) | 0.212 | -0.90 | -300.0 | -300.0 | -300.0 | 0.0 % | -24.9 | +0.00 | 0.0 % |
| ir_mirror / ir_mirror | 0.915 | -0.05 | -300.0 | -300.0 | -300.0 | 0.0 % | -24.9 | +0.00 | 9.5 % |

## X, 10.000 GHz (30509 pieces, 12 classes, 26 s)

### Consistency with the stored S3

| Pol | max |sum - stored| / max |stored| | median |sum - stored| / |stored| | median sum | median stored |
|---|---|---|---|---|
| HH | 4.7e-01 | 4.4e-02 | -28.1 | -28.2 |
| VV | 4.2e-01 | 4.0e-02 | -27.2 | -27.2 |
| HV | 4.3e-01 | 4.1e-02 | -31.3 | -31.3 |

### Symmetry check (--sym): 16068 representative directions computed, the other 49092 by the symmetries, as S3

| Pol | expanded vs stored: max / max | expanded vs stored: median | expanded vs direct: max / max | expanded vs direct: median | share |expanded / direct| off by > 1 dB |
|---|---|---|---|---|---|
| HH | 3.5e-08 | 2.2e-08 | 4.7e-01 | 4.4e-02 | 29.2 % |
| VV | 4.4e-08 | 2.2e-08 | 3.9e-01 | 4.0e-02 | 28.0 % |
| HV | 3.6e-08 | 2.2e-08 | 4.3e-01 | 4.1e-02 | 29.4 % |

Effect on the S3 total (S2 + edges + double diffraction), edges by the symmetries (as stored) vs edges computed in every direction; |change| = |20 log10(|S3 sym| / |S3 direct|)|, shares and quantiles solid-angle weighted:

| Pol | median S3 sym | median S3 direct | median |change| (dB) | 95 % |change| | max |change| | > 1 dB | > 3 dB | > 1 dB where S3 direct >= its median |
|---|---|---|---|---|---|---|---|---|
| HH | -10.7 | -10.7 | 0.02 | 0.72 | 19.9 | 2.9 % | 0.3 % | 0.6 % |
| VV | -10.8 | -10.8 | 0.02 | 0.74 | 26.5 | 3.0 % | 0.3 % | 1.0 % |
| HV | -24.9 | -24.9 | 0.04 | 2.53 | 30.7 | 15.9 % | 3.8 % | 5.2 % |

S2 HV median -26.2, S3 HV median -24.9 (+1.3 dB), first-order edges HV median -31.3 dBsm.

### Per class

| Class | Length (m) | |w|^2 (dB) | HH med | VV med | HV med | HV dominant | S3 HV med without | change of the S3 HV med | |change| > 1 dB |
|---|---|---|---|---|---|---|---|---|---|
| carbon_carbon (open sheet edge); carbon_carbon / carbon_carbon | 10.499 | -0.06 | -31.2 | -30.2 | -33.4 | 50.6 % | -25.7 | -0.78 | 61.7 % |
| ram_generic (open sheet edge); ram_generic / ram_generic | 75.991 | -12.91 | -35.4 | -34.4 | -38.7 | 9.4 % | -25.1 | -0.15 | 45.1 % |
| gfrp (open sheet edge); gfrp / gfrp | 79.481 | -10.87 | -37.8 | -36.4 | -40.8 | 11.4 % | -25.1 | -0.23 | 39.7 % |
| generic_metal / gfrp | 4.765 | -4.73 | -47.7 | -43.4 | -48.6 | 0.3 % | -24.9 | +0.04 | 14.3 % |
| carbon_carbon / generic_metal | 1.497 | -0.03 | -46.8 | -46.2 | -58.2 | 0.1 % | -24.9 | +0.03 | 8.4 % |
| gfrp / ram_generic | 1.582 | -13.00 | -57.8 | -54.8 | -60.0 | 0.0 % | -24.9 | -0.00 | 0.7 % |
| c_sic / c_sic | 0.789 | -0.13 | -54.7 | -55.8 | -61.2 | 0.3 % | -24.9 | -0.04 | 6.9 % |
| generic_metal / ram_generic | 0.126 | -4.25 | -79.6 | -80.0 | -112.7 | 0.0 % | -24.9 | +0.00 | 0.2 % |
| cfrp / ram_generic | 0.859 | -4.30 | -80.8 | -90.0 | -120.1 | 0.0 % | -24.9 | -0.02 | 1.9 % |
| gfrp / ir_mirror | 0.262 | -4.77 | -300.0 | -300.0 | -300.0 | 0.0 % | -24.9 | -0.00 | 0.6 % |
| gold_canopy (open sheet edge) | 0.212 | -0.90 | -300.0 | -300.0 | -300.0 | 0.0 % | -24.9 | +0.00 | 0.0 % |
| ir_mirror / ir_mirror | 0.915 | -0.05 | -300.0 | -300.0 | -300.0 | 0.0 % | -24.9 | +0.03 | 5.0 % |

## Ku, 15.000 GHz (30609 pieces, 12 classes, 28 s)

### Consistency with the stored S3

| Pol | max |sum - stored| / max |stored| | median |sum - stored| / |stored| | median sum | median stored |
|---|---|---|---|---|
| HH | 5.2e-01 | 5.2e-02 | -28.9 | -28.9 |
| VV | 6.1e-01 | 4.9e-02 | -27.9 | -27.9 |
| HV | 5.0e-01 | 6.0e-02 | -33.4 | -33.3 |

### Symmetry check (--sym): 16068 representative directions computed, the other 49092 by the symmetries, as S3

| Pol | expanded vs stored: max / max | expanded vs stored: median | expanded vs direct: max / max | expanded vs direct: median | share |expanded / direct| off by > 1 dB |
|---|---|---|---|---|---|
| HH | 2.6e-08 | 2.2e-08 | 5.2e-01 | 5.2e-02 | 32.2 % |
| VV | 3.0e-08 | 2.2e-08 | 6.0e-01 | 5.0e-02 | 31.1 % |
| HV | 3.7e-08 | 2.2e-08 | 5.0e-01 | 6.0e-02 | 34.2 % |

Effect on the S3 total (S2 + edges + double diffraction), edges by the symmetries (as stored) vs edges computed in every direction; |change| = |20 log10(|S3 sym| / |S3 direct|)|, shares and quantiles solid-angle weighted:

| Pol | median S3 sym | median S3 direct | median |change| (dB) | 95 % |change| | max |change| | > 1 dB | > 3 dB | > 1 dB where S3 direct >= its median |
|---|---|---|---|---|---|---|---|---|
| HH | -11.0 | -11.0 | 0.02 | 0.73 | 34.8 | 3.0 % | 0.4 % | 0.4 % |
| VV | -11.0 | -11.0 | 0.02 | 0.79 | 21.8 | 3.2 % | 0.4 % | 0.6 % |
| HV | -24.7 | -24.7 | 0.05 | 2.65 | 32.8 | 17.0 % | 4.2 % | 6.3 % |

S2 HV median -25.6, S3 HV median -24.7 (+0.9 dB), first-order edges HV median -33.4 dBsm.

### Per class

| Class | Length (m) | |w|^2 (dB) | HH med | VV med | HV med | HV dominant | S3 HV med without | change of the S3 HV med | |change| > 1 dB |
|---|---|---|---|---|---|---|---|---|---|
| carbon_carbon (open sheet edge); carbon_carbon / carbon_carbon | 10.499 | -0.08 | -33.0 | -31.9 | -37.5 | 31.6 % | -24.9 | -0.24 | 50.5 % |
| ram_generic (open sheet edge); ram_generic / ram_generic | 75.991 | -9.88 | -34.6 | -33.4 | -37.9 | 24.3 % | -25.0 | -0.34 | 46.6 % |
| gfrp (open sheet edge); gfrp / gfrp | 79.481 | -8.30 | -38.2 | -36.7 | -41.7 | 9.1 % | -24.8 | -0.17 | 35.8 % |
| generic_metal / gfrp | 4.765 | -3.30 | -48.2 | -43.5 | -49.0 | 0.1 % | -24.7 | -0.02 | 12.3 % |
| gfrp / ram_generic | 1.582 | -9.14 | -55.9 | -52.8 | -58.1 | 0.0 % | -24.7 | -0.02 | 1.3 % |
| carbon_carbon / generic_metal | 1.497 | -0.04 | -49.7 | -50.0 | -60.6 | 0.0 % | -24.7 | -0.01 | 6.3 % |
| c_sic / c_sic | 0.789 | -0.16 | -56.1 | -57.5 | -62.5 | 0.2 % | -24.6 | +0.03 | 5.2 % |
| generic_metal / ram_generic | 0.126 | -3.92 | -80.9 | -81.0 | -106.9 | 0.0 % | -24.7 | -0.02 | 1.0 % |
| cfrp / ram_generic | 0.859 | -3.98 | -84.6 | -94.2 | -124.4 | 0.0 % | -24.6 | +0.00 | 1.6 % |
| gfrp / ir_mirror | 0.262 | -3.34 | -300.0 | -300.0 | -300.0 | 0.0 % | -24.7 | -0.01 | 0.7 % |
| gold_canopy (open sheet edge) | 0.212 | -0.90 | -300.0 | -300.0 | -300.0 | 0.0 % | -24.7 | +0.00 | 0.0 % |
| ir_mirror / ir_mirror | 0.915 | -0.05 | -300.0 | -300.0 | -300.0 | 0.0 % | -24.6 | +0.02 | 3.7 % |

Total 149 s.
