# FR: analyses after the full run of 2026-12-04 03:06 (diagnostics/post_run.py)

## 1. Edge weights |w|^2 in the new S3

Report: fringe terms of a perfect conductor times w = (q_a + q_b) / 2, q = rho^p, rho = -(gamma_TE + gamma_TM) / 2 at normal incidence, p = 2 for the transparent types, 1 for the others (physics.edge_rho_power); first-order approximation

| Band | Faces | Length (m) | |w|^2 reported (dB) | expected rho^p (dB) | rho alone (dB) | check |
|---|---|---|---|---|---|---|
| S | generic_metal / gfrp | 4.765 | -6.31 | -6.31 | -5.25 | ok |
| S | gfrp (open sheet edge); gfrp / gfrp | 79.481 | -26.97 | -26.97 | -13.49 | ok |
| S | gfrp / ir_mirror | 0.262 | -6.36 | -6.36 | -5.27 | ok |
| S | gfrp / ram_generic | 1.582 | -15.70 | -15.70 | -13.75 | ok |
| S | gold_canopy (open sheet edge) | 0.212 | -0.90 | -0.90 | -0.45 | ok |
| S | ir_mirror / ir_mirror | 0.915 | -0.05 | -0.05 | -0.02 | ok |
| C | generic_metal / gfrp | 4.765 | -6.22 | -6.22 | -3.91 | ok |
| C | gfrp (open sheet edge); gfrp / gfrp | 79.481 | -16.61 | -16.61 | -8.31 | ok |
| C | gfrp / ir_mirror | 0.262 | -6.27 | -6.27 | -3.93 | ok |
| C | gfrp / ram_generic | 1.582 | -17.95 | -17.95 | -11.02 | ok |
| C | gold_canopy (open sheet edge) | 0.212 | -0.90 | -0.90 | -0.45 | ok |
| C | ir_mirror / ir_mirror | 0.915 | -0.05 | -0.05 | -0.02 | ok |
| X | generic_metal / gfrp | 4.765 | -4.73 | -4.73 | -2.60 | ok |
| X | gfrp (open sheet edge); gfrp / gfrp | 79.481 | -10.87 | -10.87 | -5.43 | ok |
| X | gfrp / ir_mirror | 0.262 | -4.77 | -4.77 | -2.61 | ok |
| X | gfrp / ram_generic | 1.582 | -13.00 | -13.00 | -8.60 | ok |
| X | gold_canopy (open sheet edge) | 0.212 | -0.90 | -0.90 | -0.45 | ok |
| X | ir_mirror / ir_mirror | 0.915 | -0.05 | -0.05 | -0.02 | ok |
| Ku | generic_metal / gfrp | 4.765 | -3.30 | -3.30 | -1.86 | ok |
| Ku | gfrp (open sheet edge); gfrp / gfrp | 79.481 | -8.30 | -8.30 | -4.15 | ok |
| Ku | gfrp / ir_mirror | 0.262 | -3.34 | -3.34 | -1.88 | ok |
| Ku | gfrp / ram_generic | 1.582 | -9.14 | -9.14 | -6.75 | ok |
| Ku | gold_canopy (open sheet edge) | 0.212 | -0.90 | -0.90 | -0.45 | ok |
| Ku | ir_mirror / ir_mirror | 0.915 | -0.05 | -0.05 | -0.02 | ok |

Classes checked: 48 (only those with a transparent material or a mismatch listed); every reported weight equals rho^p.

## 2. S2 vs S3, cross polarisation first (point 8)

Solid-angle weighted, main grid. med = median, mean = power mean, both in dBsm; c = band centre, b = mean |S|^2 over the band's frequencies; edges = first-order fringe + double diffraction (Se), dd = double diffraction alone; 'edges > S2' = share of the sphere where |Se|^2 > |S2|^2 at the band centre; before = the S3 of 3 Dec 2026 (edge weights rho).

| Band | Pol | S2 med c | S3 med c | S3 - S2 med c | S2 med b | S3 med b | S3 mean b | edges med c | dd med c | edges > S2 | before |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S | HH | -11.6 | -11.2 | +0.4 | -10.4 | -10.1 | -9.0 | -22.4 | -68.7 | 7 % | -11.1 |
| S | VV | -11.2 | -10.8 | +0.4 | -10.1 | -9.7 | -8.4 | -21.7 | -71.9 | 8 % | -10.8 |
| S | HV | -26.9 | -22.8 | +4.1 | -25.6 | -21.0 | -17.7 | -25.6 | -76.7 | 45 % | -22.6 |
| C | HH | -11.4 | -11.3 | +0.2 | -10.4 | -10.2 | -9.0 | -26.8 | -69.7 | 3 % |  |
| C | VV | -11.4 | -11.2 | +0.2 | -10.4 | -10.1 | -8.9 | -25.7 | -71.3 | 4 % |  |
| C | HV | -25.9 | -24.8 | +1.1 | -24.9 | -23.3 | -18.1 | -30.4 | -70.4 | 26 % |  |
| X | HH | -10.8 | -10.7 | +0.1 | -10.3 | -10.2 | -8.7 | -28.1 | -60.3 | 2 % |  |
| X | VV | -11.0 | -10.8 | +0.2 | -10.4 | -10.2 | -8.5 | -27.2 | -61.4 | 3 % |  |
| X | HV | -26.2 | -24.9 | +1.4 | -25.3 | -23.8 | -17.2 | -31.2 | -65.8 | 24 % |  |
| Ku | HH | -11.1 | -11.0 | +0.1 | -10.1 | -10.0 | -7.5 | -28.9 | -55.1 | 2 % | -11.0 |
| Ku | VV | -11.1 | -11.0 | +0.1 | -10.0 | -9.8 | -7.5 | -27.9 | -57.0 | 2 % | -11.0 |
| Ku | HV | -25.5 | -24.6 | +0.9 | -24.4 | -23.2 | -16.3 | -33.3 | -60.3 | 16 % | -24.3 |

Extract for the other PC: `Documentation/Working_notes/data/FR_S2_S3_1deg.npz` (14.2 MB; 1 deg grid, band centre: complex S2_/Se_/Sdd_<band>_<pol>, band mean power P2b_ / P3b_<band>_<pol>_dbsm; az_deg, el_deg, f_<band>_hz).

## 3. Open sheet edges near grazing (point 7)

See `FR_sheet_weight.md`.

