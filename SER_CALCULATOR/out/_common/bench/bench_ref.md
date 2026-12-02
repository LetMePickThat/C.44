# S2 GPU engine bench -- ref

2026-12-02 19:01; 256 directions per model spread over its computed directions; max_bounces 3; times per direction (ms), whole run / directions.

| Model | Band | Kernel | Triangles | full | 1 frequency | 1st bounce only | per-frequency share | bounces >= 2 share | rays / dir | rays hitting (bounce 1) | missed | hits bounces >= 2 / dir |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| FR | S | tree | 249734 | 0.61 | 0.37 | 0.18 | 40 % | 70 % | 2.47e+04 | 1.38e+04 | 44 % | 2.07e+03 |
| FR | Ku | tree | 249734 | 2.42 | 1.54 | 0.76 | 36 % | 69 % | 1.51e+05 | 8.45e+04 | 44 % | 1.27e+04 |
| US_B | S | pec | 531906 | 1.50 | 0.53 | 0.25 | 65 % | 83 % | 4.23e+04 | 2.78e+04 | 34 % | 3.73e+03 |
| US_B | Ku | pec | 531906 | 2.70 | 2.04 | 0.93 | 25 % | 66 % | 2.58e+05 | 1.7e+05 | 34 % | 2.29e+04 |
| CYL_D25_L100 | S | pec | 1024 | 0.12 | 0.03 | 0.06 | 73 % | 53 % | 1.46e+04 | 8.43e+03 | 42 % | 0 |
| CYL_D25_L100 | Ku | pec | 1024 | 0.32 | 0.10 | 0.22 | 70 % | 30 % | 8.92e+04 | 5.17e+04 | 42 % | 0 |
| F-117A | S | tree | 5258 | 34.04 | 11.49 | 12.18 | 66 % | 64 % | 8.85e+06 | 2.77e+06 | 69 % | 1.51e+05 |
| F-117A | Ku | tree | 5258 | 186.52 | 51.18 | 71.28 | 73 % | 62 % | 5.42e+07 | 1.7e+07 | 69 % | 9.25e+05 |
