# CYL_D50_L100 -- cylinder of the MathWorks rcscylinder example

2026-12-01 20:58; r = 0.250 m, h = 1.000 m (from the mesh); cut in a plane containing the axis; band centre; el_MW = 90 deg - angle from the nose.

| Band | f (GHz) | Result | Pol | Broadside el 0 (dBsm) | Nose end el +90 | Tail end el -90 | Max |
|---|---|---|---|---|---|---|---|
| S | 2.765 | S1 | HH | +11.6 | +16.1 | +16.1 | +16.1 |
| S | 2.765 | S1 | VV | +11.6 | +16.1 | +16.1 | +16.1 |
| S | 2.765 | S3 | HH | +11.6 | +16.2 | +16.2 | +16.2 |
| S | 2.765 | S3 | VV | +11.6 | +16.2 | +16.2 | +16.2 |
| S | 2.765 | closed form | - | +11.6 | +16.2 | +16.2 | +16.2 |
| Ku | 14.000 | S1 | HH | +18.8 | +30.2 | +30.2 | +30.2 |
| Ku | 14.000 | S1 | VV | +18.8 | +30.2 | +30.2 | +30.2 |
| Ku | 14.000 | S3 | HH | +18.8 | +30.2 | +30.2 | +30.2 |
| Ku | 14.000 | S3 | VV | +18.8 | +30.2 | +30.2 | +30.2 |
| Ku | 14.000 | closed form | - | +18.7 | +30.2 | +30.2 | +30.2 |

Closed form row: broadside = 2 pi r h^2 / lambda, ends = 4 pi (pi r^2)^2 / lambda^2 (flat disc, normal incidence); max of the PO side + discs curve. MathWorks cylinder (r 0.125 m, h 1 m) at 3.5 GHz: broadside +9.6 dBsm, ends +6.2 dBsm.
