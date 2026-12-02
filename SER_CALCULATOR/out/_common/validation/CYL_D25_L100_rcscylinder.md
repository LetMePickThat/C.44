# CYL_D25_L100 -- cylinder of the MathWorks rcscylinder example

2026-12-01 20:59; r = 0.125 m, h = 1.000 m (from the mesh); cut in a plane containing the axis; band centre; el_MW = 90 deg - angle from the nose.

| Band | f (GHz) | Result | Pol | Broadside el 0 (dBsm) | Nose end el +90 | Tail end el -90 | Max |
|---|---|---|---|---|---|---|---|
| S | 2.765 | S1 | HH | +8.6 | +4.2 | +4.2 | +8.6 |
| S | 2.765 | S1 | VV | +8.6 | +4.2 | +4.2 | +8.6 |
| S | 2.765 | S3 | HH | +8.6 | +4.7 | +4.1 | +8.6 |
| S | 2.765 | S3 | VV | +8.7 | +4.7 | +4.1 | +8.7 |
| S | 2.765 | closed form | - | +8.6 | +4.1 | +4.1 | +8.6 |
| Ku | 14.000 | S1 | HH | +15.5 | +18.2 | +18.2 | +18.2 |
| Ku | 14.000 | S1 | VV | +15.5 | +18.2 | +18.2 | +18.2 |
| Ku | 14.000 | S3 | HH | +15.5 | +18.3 | +18.2 | +18.3 |
| Ku | 14.000 | S3 | VV | +15.5 | +18.3 | +18.2 | +18.3 |
| Ku | 14.000 | closed form | - | +15.6 | +18.2 | +18.2 | +18.2 |

Closed form row: broadside = 2 pi r h^2 / lambda, ends = 4 pi (pi r^2)^2 / lambda^2 (flat disc, normal incidence); max of the PO side + discs curve. MathWorks cylinder (r 0.125 m, h 1 m) at 3.5 GHz: broadside +9.6 dBsm, ends +6.2 dBsm.
