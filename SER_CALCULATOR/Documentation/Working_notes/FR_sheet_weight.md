# FR: weight of the zero-thickness sheets near grazing (point 7)

Stored S3 of C:\Users\MAIN_PC\Documents\TLW\RADARv6\SER_CALCULATOR\out\FR\S3\FR_S3.npz (its own edge weights: see its report); the at-risk fringe weighted both ways, rho and rho^p; grazing = within 15 deg of the plane of an open-edge group (normals within 5 deg); assumed excess of the at-risk fringe 10 dB (MoM of plates: 6-18 dB); 1 deg grid, band centre; CPU.

Parts: 67 (2.091 m2, 0 closed); open edges: 4002 (18.21 m).

## Parts (15 longest open edges)

| Part | Area (m2) | Open edge (m) | Materials (area share) |
|---|---|---|---|
| 0 | 1.0052 | 2.67 | ram_generic 67 %, gfrp 28 %, ir_mirror 5 %, generic_metal 1 % |
| 66 | 0.1782 | 2.22 | ram_generic 100 % |
| 50 | 0.0138 | 1.21 | ram_generic 100 % |
| 51 | 0.0138 | 1.21 | ram_generic 100 % |
| 13 | 0.5227 | 1.11 | ram_generic 40 %, c_sic 27 %, carbon_carbon 15 %, cfrp 9 %, gfrp 9 %, generic_metal 1 % |
| 30 | 0.0447 | 0.48 | carbon_carbon 100 %, gfrp 0 % |
| 33 | 0.0447 | 0.48 | carbon_carbon 100 %, gfrp 0 % |
| 32 | 0.0447 | 0.48 | carbon_carbon 100 %, gfrp 0 % |
| 31 | 0.0447 | 0.48 | carbon_carbon 100 %, gfrp 0 % |
| 24 | 0.0092 | 0.35 | gfrp 100 % |
| 28 | 0.0092 | 0.35 | gfrp 100 % |
| 22 | 0.0092 | 0.35 | gfrp 100 % |
| 26 | 0.0092 | 0.35 | gfrp 100 % |
| 57 | 0.0072 | 0.34 | ram_generic 100 % |
| 56 | 0.0072 | 0.34 | ram_generic 100 % |

Open-edge groups (sheet x plane): 1159.

## S, 3.000 GHz (4002 pieces, 138 s)

| Pol | Weights | Sphere share grazing a sheet | |R|^2 / |S|^2 > -10 dB | > -3 dB | > 0 dB | Change of the total if R is 10 dB too high: median / 95 % / max (dB, grazing directions) | share > 1 dB |
|---|---|---|---|---|---|---|---|
| HH | rho (p = 1) | 100.0 % | 0.6 % | 0.1 % | 0.1 % | 0.04 / 0.34 / 9.0 | 1.0 % |
| HH | rho^p (physics.edge_rho_power) | 100.0 % | 0.6 % | 0.1 % | 0.1 % | 0.04 / 0.34 / 9.0 | 1.0 % |
| VV | rho (p = 1) | 100.0 % | 0.5 % | 0.2 % | 0.1 % | 0.05 / 0.34 / 27.0 | 0.8 % |
| VV | rho^p (physics.edge_rho_power) | 100.0 % | 0.5 % | 0.2 % | 0.1 % | 0.05 / 0.34 / 27.0 | 0.8 % |
| HV | rho (p = 1) | 100.0 % | 2.0 % | 0.5 % | 0.2 % | 0.11 / 0.72 / 22.5 | 3.0 % |
| HV | rho^p (physics.edge_rho_power) | 100.0 % | 2.0 % | 0.5 % | 0.2 % | 0.11 / 0.72 / 22.5 | 3.0 % |

## C, 6.000 GHz (4010 pieces, 138 s)

| Pol | Weights | Sphere share grazing a sheet | |R|^2 / |S|^2 > -10 dB | > -3 dB | > 0 dB | Change of the total if R is 10 dB too high: median / 95 % / max (dB, grazing directions) | share > 1 dB |
|---|---|---|---|---|---|---|---|
| HH | rho (p = 1) | 100.0 % | 0.2 % | 0.0 % | 0.0 % | 0.02 / 0.16 / 8.2 | 0.4 % |
| HH | rho^p (physics.edge_rho_power) | 100.0 % | 0.2 % | 0.0 % | 0.0 % | 0.02 / 0.16 / 8.2 | 0.4 % |
| VV | rho (p = 1) | 100.0 % | 0.2 % | 0.0 % | 0.0 % | 0.02 / 0.16 / 7.7 | 0.3 % |
| VV | rho^p (physics.edge_rho_power) | 100.0 % | 0.2 % | 0.0 % | 0.0 % | 0.02 / 0.16 / 7.7 | 0.3 % |
| HV | rho (p = 1) | 100.0 % | 1.2 % | 0.4 % | 0.2 % | 0.06 / 0.49 / 20.7 | 1.9 % |
| HV | rho^p (physics.edge_rho_power) | 100.0 % | 1.2 % | 0.4 % | 0.2 % | 0.06 / 0.49 / 20.7 | 1.9 % |

## X, 10.000 GHz (4018 pieces, 139 s)

| Pol | Weights | Sphere share grazing a sheet | |R|^2 / |S|^2 > -10 dB | > -3 dB | > 0 dB | Change of the total if R is 10 dB too high: median / 95 % / max (dB, grazing directions) | share > 1 dB |
|---|---|---|---|---|---|---|---|
| HH | rho (p = 1) | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.01 / 0.09 / 6.0 | 0.1 % |
| HH | rho^p (physics.edge_rho_power) | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.01 / 0.09 / 6.0 | 0.1 % |
| VV | rho (p = 1) | 100.0 % | 0.1 % | 0.0 % | 0.0 % | 0.01 / 0.09 / 5.1 | 0.1 % |
| VV | rho^p (physics.edge_rho_power) | 100.0 % | 0.1 % | 0.0 % | 0.0 % | 0.01 / 0.09 / 5.1 | 0.1 % |
| HV | rho (p = 1) | 100.0 % | 0.3 % | 0.1 % | 0.0 % | 0.03 / 0.22 / 25.6 | 0.4 % |
| HV | rho^p (physics.edge_rho_power) | 100.0 % | 0.3 % | 0.1 % | 0.0 % | 0.03 / 0.22 / 25.6 | 0.4 % |

## Ku, 15.000 GHz (4078 pieces, 141 s)

| Pol | Weights | Sphere share grazing a sheet | |R|^2 / |S|^2 > -10 dB | > -3 dB | > 0 dB | Change of the total if R is 10 dB too high: median / 95 % / max (dB, grazing directions) | share > 1 dB |
|---|---|---|---|---|---|---|---|
| HH | rho (p = 1) | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.01 / 0.09 / 2.8 | 0.1 % |
| HH | rho^p (physics.edge_rho_power) | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.01 / 0.09 / 2.8 | 0.1 % |
| VV | rho (p = 1) | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.01 / 0.08 / 5.2 | 0.1 % |
| VV | rho^p (physics.edge_rho_power) | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.01 / 0.08 / 5.2 | 0.1 % |
| HV | rho (p = 1) | 100.0 % | 0.4 % | 0.1 % | 0.1 % | 0.03 / 0.24 / 11.5 | 0.6 % |
| HV | rho^p (physics.edge_rho_power) | 100.0 % | 0.4 % | 0.1 % | 0.1 % | 0.03 / 0.24 / 11.5 | 0.6 % |

Total 578 s.
