# Materials checks -- the material path of the GPU engine

SER_CALCULATOR 0.7.0; 2026-12-02 00:34; tolerance 0.5 dB; reflection tables by 0.5 deg of incidence.

## 1. Plate seen face on (0.3 m square), |S / S_pec|^2 against |gamma|^2

| Material | Type | Band | Worst gap (dB) | Worst phase gap vs -gamma (deg) | |gamma|^2 at the band centre (dB) | Result |
|---|---|---|---|---|---|---|
| aluminium | pec | S | 0.0000 | 0.000 | +0.00 | pass |
| cfrp | conductor | S | 0.0000 | 0.000 | -0.05 | pass |
| gfrp | dielectric | S | 0.0000 | 0.000 | -8.89 | pass |
| ram_generic | coated_pec | S | 0.0000 | 0.000 | -8.35 | pass |
| plexiglas | slab | S | 0.0000 | 0.000 | -7.81 | pass |
| gold_canopy | resistive_sheet | S | 0.0000 | 0.000 | -0.45 | pass |
| ir_mirror | resistive_sheet | S | 0.0000 | 0.000 | -0.01 | pass |
| aluminium | pec | Ku | 0.0000 | 0.000 | +0.00 | pass |
| cfrp | conductor | Ku | 0.0000 | 0.000 | -0.11 | pass |
| gfrp | dielectric | Ku | 0.0000 | 0.000 | -8.89 | pass |
| ram_generic | coated_pec | Ku | 0.0000 | 0.000 | -10.92 | pass |
| plexiglas | slab | Ku | 0.0000 | 0.000 | -11.43 | pass |
| gold_canopy | resistive_sheet | Ku | 0.0000 | 0.000 | -0.45 | pass |
| ir_mirror | resistive_sheet | Ku | 0.0000 | 0.000 | -0.01 | pass |

## 2. Material kernel with an all-aluminium table against the perfect-conductor kernel (3 bounces)

| Model | Band | Directions | max |S_mat - S_pec| / max |S_pec| | Result |
|---|---|---|---|---|
| FR | S | 64 | 6.10e-08 | pass |
| FR | Ku | 64 | 6.89e-08 | pass |
| FR_B | S | 64 | 5.45e-08 | pass |
| FR_B | Ku | 64 | 8.67e-08 | pass |
| US | S | 64 | 1.02e-07 | pass |
| US | Ku | 64 | 4.90e-08 | pass |
| US_B | S | 64 | 5.34e-08 | pass |
| US_B | Ku | 64 | 1.92e-08 | pass |
| CYL_D50_L100 | S | 64 | 8.65e-08 | pass |
| CYL_D50_L100 | Ku | 64 | 3.49e-08 | pass |
| CYL_D25_L100 | S | 64 | 1.20e-07 | pass |
| CYL_D25_L100 | Ku | 64 | 6.50e-08 | pass |
| F-117A | S | 64 | 1.58e-07 | pass |
| F-117A | Ku | 64 | 1.55e-07 | pass |

Overall: PASS.
