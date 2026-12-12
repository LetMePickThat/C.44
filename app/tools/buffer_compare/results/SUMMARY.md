# S buffer 25 J vs 50 J: results (12 December 2026, model V6.57.1)

Scratch study, not a reference case. One volume (box phi 20-70, eps 0-30 deg, SW1, RR target 120 s), every other
parameter as in radar_system.toml. Each `out_<case>/` holds the case's `far_ship.json`, the two parameter files
(`p25.toml`, `p50.toml`), the optimiser reports (`out25.txt`, `out50.txt`) and results (`r25.json`, `r50.json`).
Values below: 25 J / 50 J. Verdict OK in every case for both buffers.

| Case | Longest pulse | Avg power / face | Worst-scan range | Real RR | Range at real RR | Eclipse (common S slots) |
|---|---|---|---|---|---|---|
| 800 m2, 8000 km | 0.4 / 0.4 ms | 2 / 2 kW | 8520 / 8542 km | 1 / 1 s | 13565 / 13582 km | - |
| 800 m2, 10000 km | 0.8 / 0.8 ms | 5 / 5 kW | 10243 / 10296 km | 1 / 1 s | 16595 / 16659 km | - |
| 1000 m2, 15000 km | 2.0 (x2 NC) / 4.0 ms | 18 / 17 kW | 15956 / 16457 km | 1 / 1 s | 23644 / 23896 km | 17.9 % 0.85 dB / 17.1 % 0.81 dB |
| 500 m2, 15000 km | 2.0 (x2-4 NC) / 4.0 ms | 50 / 40 kW | 15341 / 15366 km | 1 / 1 s | 23580 / 23867 km | 49 % 2.92 dB / 39 % 2.16 dB |
| 10 m2, 3000 km | 1.2 / 1.0 ms | 9 / 9 kW | 3124 / 3012 km | 1 / 1 s | 5631 / 5616 km | - |
| 10 m2, 4000 km | 2.0 (+3-4 NC edge) / 1.5 ms (x2 coh. edge) | 26 / 25 kW | 4054 / 4176 km | 1 / 1 s | 6423 / 7054 km | 25.6 % 1.28 dB / 25.2 % 1.26 dB |
| 10 m2, 5000 km | 2.0 (x3-4 NC) / 1.5 ms (x3-6) | 64 / 62 kW | 5193 / 5178 km | 1 / 1 s | 7785 / 7961 km | 62.5 % 4.26 dB / 60.3 % 4.02 dB |
| 10 m2, 6000 km | 2.0 (x3-12) / 4.0 ms (x2-4) | 145 / 118 kW | 6275 / 6332 km | 1.77 / 1.44 s | 8904 / 9431 km | 80 % 6.99 dB / 80 % 6.99 dB |

(NC = non-coherent integration.)

Reading:
- 50 J only pays once 25 J is at its 2 ms stop: then 5-20 % less average power, a few % range, a shorter real RR
  when S time binds (6000 km / 10 m2: 1.77 -> 1.44 s). No verdict changes.
- The eclipse by common transmit slots (step 4.3, not in the plan yet, step 5.2) dominates both buffers.

To check:
- 10 m2 / 5000 km, 50 J: the optimiser stays at 1.2-1.5 ms x3 NC instead of using 4 ms pulses.
- "worst scan" range above "best scan" (1000 m2 / 15000 km 25 J and 50 J, 10 m2 / 6000 km 25 J): label or logic.
- In every case: S harmonics cover the Ku channel on the same face; at the real revisits no admissible confirmation
  mode (800 / 1000 / 500 m2 cases).
