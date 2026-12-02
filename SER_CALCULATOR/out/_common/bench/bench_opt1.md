# S2 GPU engine bench -- opt1

2026-12-02 19:07; 256 directions per model spread over its computed directions; max_bounces 3; times per direction (ms), whole run / directions.

| Model | Band | Kernel | Triangles | full | 1 frequency | 1st bounce only | per-frequency share | bounces >= 2 share | rays / dir | rays hitting (bounce 1) | missed | hits bounces >= 2 / dir |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| FR | S | tree | 249734 | 1.27 | 0.38 | 0.16 | 70 % | 87 % | 2.47e+04 | 1.38e+04 | 44 % | 2.07e+03 |
| FR | Ku | tree | 249734 | 2.25 | 1.52 | 0.70 | 32 % | 69 % | 1.51e+05 | 8.45e+04 | 44 % | 1.27e+04 |
| US_B | S | pec | 531906 | 0.65 | 0.57 | 0.22 | 11 % | 66 % | 4.23e+04 | 2.78e+04 | 34 % | 3.73e+03 |
| US_B | Ku | pec | 531906 | 2.47 | 2.20 | 0.85 | 11 % | 66 % | 2.58e+05 | 1.7e+05 | 34 % | 2.29e+04 |
| CYL_D25_L100 | S | pec | 1024 | 0.05 | 0.03 | 0.04 | 42 % | 22 % | 1.46e+04 | 8.43e+03 | 42 % | 0 |
| CYL_D25_L100 | Ku | pec | 1024 | 0.20 | 0.10 | 0.18 | 51 % | 11 % | 8.92e+04 | 5.17e+04 | 42 % | 0 |
| F-117A | S | tree | 5258 | 33.04 | 11.41 | 11.83 | 65 % | 64 % | 8.85e+06 | 2.77e+06 | 69 % | 1.51e+05 |
| F-117A | Ku | tree | 5258 | 185.88 | 51.30 | 70.61 | 72 % | 62 % | 5.42e+07 | 1.7e+07 | 69 % | 9.25e+05 |

## Against ref (max |dS| / max |S|, every bounce order, frequency, polarisation)

| Model | Band | gap |
|---|---|---|
| FR | S | 0.00e+00 |
| FR | Ku | 0.00e+00 |
| US_B | S | 6.09e-06 |
| US_B | Ku | 6.70e-05 |
| CYL_D25_L100 | S | 9.05e-06 |
| CYL_D25_L100 | Ku | 1.83e-04 |
| F-117A | S | 0.00e+00 |
| F-117A | Ku | 0.00e+00 |
