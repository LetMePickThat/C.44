# S2 GPU engine bench -- opt2

2026-12-02 19:09; 256 directions per model spread over its computed directions; max_bounces 3; times per direction (ms), whole run / directions.

| Model | Band | Kernel | Triangles | full | 1 frequency | 1st bounce only | per-frequency share | bounces >= 2 share | rays / dir | rays hitting (bounce 1) | missed | hits bounces >= 2 / dir |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| FR | S | tree | 249734 | 1.36 | 0.37 | 0.15 | 73 % | 89 % | 2.47e+04 | 1.38e+04 | 44 % | 2.07e+03 |
| FR | Ku | tree | 249734 | 1.93 | 1.44 | 0.65 | 26 % | 66 % | 1.51e+05 | 8.45e+04 | 44 % | 1.27e+04 |
| US_B | S | pec | 531906 | 0.66 | 0.58 | 0.22 | 12 % | 67 % | 4.23e+04 | 2.78e+04 | 34 % | 3.73e+03 |
| US_B | Ku | pec | 531906 | 2.51 | 2.17 | 0.77 | 14 % | 69 % | 2.58e+05 | 1.7e+05 | 34 % | 2.29e+04 |
| CYL_D25_L100 | S | pec | 1024 | 0.04 | 0.03 | 0.03 | 31 % | 20 % | 1.46e+04 | 8.43e+03 | 42 % | 0 |
| CYL_D25_L100 | Ku | pec | 1024 | 0.15 | 0.10 | 0.12 | 35 % | 17 % | 8.92e+04 | 5.17e+04 | 42 % | 0 |
| F-117A | S | tree | 5258 | 17.77 | 9.02 | 8.05 | 49 % | 55 % | 8.85e+06 | 2.77e+06 | 69 % | 1.51e+05 |
| F-117A | Ku | tree | 5258 | 72.26 | 37.18 | 44.93 | 49 % | 38 % | 5.42e+07 | 1.7e+07 | 69 % | 9.25e+05 |

## Against ref (max |dS| / max |S|, every bounce order, frequency, polarisation)

| Model | Band | gap |
|---|---|---|
| FR | S | 0.00e+00 |
| FR | Ku | 0.00e+00 |
| US_B | S | 1.02e-06 |
| US_B | Ku | 6.93e-06 |
| CYL_D25_L100 | S | 1.19e-06 |
| CYL_D25_L100 | Ku | 1.85e-05 |
| F-117A | S | 0.00e+00 |
| F-117A | Ku | 0.00e+00 |
