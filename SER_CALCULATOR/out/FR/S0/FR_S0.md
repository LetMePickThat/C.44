# S0 -- mesh FR

Source: `models/FR.obj` (unchanged); repaired model: `models/FR_S0_repaired.obj`; SER_CALCULATOR 0.7.0; 2026-12-02 19:46.
OBJ frame = ship frame (nose +Z, az +90 +X, el +90 +Y), metres.

## Geometry

| Quantity | Value |
|---|---|
| Objects | 1 |
| Vertices read / after welding | 46281 / 126858 |
| Polygons read (by number of sides) | 3: 560, 4: 43630, 5: 30, 6: 42, 7: 8, 32: 29 |
| Non-convex polygons (ear-clipped) | 64 |
| Non-planar polygons (deviation > 1e-05 m) / max deviation | 110 / 0.000126 m |
| Triangles before / after cleaning | 88988 / 249734 |
| Extent x × y × z | 0.363 × 0.363 × 1.211 m (diagonal 1.315 m) |
| Total area (two-sided triangles counted once) | 2.0898 m² |
| Facet edges: median / 99 % / max | 0.00567 / 0.0274 / 0.136 m |
| λ S band (2.6–2.93 GHz) | 10.23–11.53 cm; kL = 72–81 |
| λ Ku band (13.5–14.5 GHz) | 2.07–2.22 cm; kL = 372–400 |

## Cleaning

| Defect | Count | Treatment |
|---|---|---|
| Triangles collapsed by welding | 0 | removed |
| Degenerate triangles (area < 1e-14 m²) | 0 | removed |
| Exact duplicates | 0 | removed |
| Back-to-back pairs (same vertices, opposite winding) | 0 | merged into one two-sided triangle |

## Refinement of the curved surfaces

Faces meeting at less than 30.0 deg refined until neighbouring normals differ by at most 2.8125 deg, edges shorter than 0.5 lambda_min left: 88988 -> 249734 triangles in 5 passes (edges split per pass: 24772, 53566, 2079, 192, 32). Surface moved by more than 1 mm from the source: 0.00 % of the area (0 m²); largest vertex displacement 1.0 mm.

## Topology (after welding, cleaning, orientation and refinement)

| Quantity | Value |
|---|---|
| Edges: total / boundary / 2 faces / more than 2 faces | 376550 / 3898 / 372652 / 0 |
| Inconsistent edges before / after orientation | 0 / 0 |
| Orientation conflicts left (non-orientable surface or edges > 2 faces) | 0 |
| Connected components: total / closed | 67 / 0 |
| Boundary loops: real openings / zero-width cracks | 92 / 0 |
| Two-sided triangles (merged back-to-back pairs) | 0 |

### Components

| # | Objects | Triangles | Boundary edges | Edges > 2 faces | Closed | Signed volume (m³) | Flipped outward |
|---|---|---|---|---|---|---|---|
| 0 | satellite_FR.004 | 135664 | 330 | 0 | no | 4.223e-02 | no |
| 13 | satellite_FR.004 | 44430 | 128 | 0 | no | 1.126e-02 | no |
| 29 | satellite_FR.004 | 3998 | 32 | 0 | no | 1.118e-05 | no |
| 23 | satellite_FR.004 | 3998 | 32 | 0 | no | 1.118e-05 | no |
| 25 | satellite_FR.004 | 3998 | 32 | 0 | no | 1.118e-05 | no |
| 27 | satellite_FR.004 | 3998 | 32 | 0 | no | 1.118e-05 | no |
| 66 | satellite_FR.004 | 3424 | 256 | 0 | no | 1.063e-02 | no |
| 31 | satellite_FR.004 | 3070 | 64 | 0 | no | 3.391e-04 | no |
| 33 | satellite_FR.004 | 3070 | 64 | 0 | no | 3.391e-04 | no |
| 32 | satellite_FR.004 | 3070 | 64 | 0 | no | 3.391e-04 | no |
| 30 | satellite_FR.004 | 3070 | 64 | 0 | no | 3.391e-04 | no |
| 51 | satellite_FR.004 | 2592 | 656 | 0 | no | 3.179e-04 | no |
| 50 | satellite_FR.004 | 2592 | 656 | 0 | no | 3.179e-04 | no |
| 35 | satellite_FR.004 | 1502 | 32 | 0 | no | 7.556e-07 | no |
| 37 | satellite_FR.004 | 1502 | 32 | 0 | no | 7.556e-07 | no |
| 34 | satellite_FR.004 | 1502 | 32 | 0 | no | 7.556e-07 | no |
| 39 | satellite_FR.004 | 1502 | 32 | 0 | no | 7.556e-07 | no |
| 38 | satellite_FR.004 | 1502 | 32 | 0 | no | 7.556e-07 | no |
| 45 | satellite_FR.004 | 1502 | 32 | 0 | no | 7.556e-07 | no |
| 44 | satellite_FR.004 | 1502 | 32 | 0 | no | 7.556e-07 | no |
| 43 | satellite_FR.004 | 1502 | 32 | 0 | no | 7.556e-07 | no |
| 42 | satellite_FR.004 | 1502 | 32 | 0 | no | 7.556e-07 | no |
| 41 | satellite_FR.004 | 1502 | 32 | 0 | no | 7.556e-07 | no |
| 40 | satellite_FR.004 | 1502 | 32 | 0 | no | 7.556e-07 | no |
| 48 | satellite_FR.004 | 1502 | 32 | 0 | no | 7.556e-07 | no |
| 49 | satellite_FR.004 | 1502 | 32 | 0 | no | 7.556e-07 | no |
| 46 | satellite_FR.004 | 1502 | 32 | 0 | no | 7.556e-07 | no |
| 47 | satellite_FR.004 | 1502 | 32 | 0 | no | 7.556e-07 | no |
| 36 | satellite_FR.004 | 1502 | 32 | 0 | no | 7.556e-07 | no |
| 63 | satellite_FR.004 | 990 | 32 | 0 | no | 1.157e-07 | no |
| 61 | satellite_FR.004 | 990 | 32 | 0 | no | 1.157e-07 | no |
| 59 | satellite_FR.004 | 990 | 32 | 0 | no | 1.157e-07 | no |
| 65 | satellite_FR.004 | 990 | 32 | 0 | no | 1.157e-07 | no |
| 62 | satellite_FR.004 | 704 | 64 | 0 | no | 4.338e-06 | no |
| 60 | satellite_FR.004 | 704 | 64 | 0 | no | 4.338e-06 | no |
| 58 | satellite_FR.004 | 704 | 64 | 0 | no | 4.338e-06 | no |
| 64 | satellite_FR.004 | 704 | 64 | 0 | no | 4.338e-06 | no |
| 56 | satellite_FR.004 | 278 | 24 | 0 | no | 1.370e-05 | no |
| 57 | satellite_FR.004 | 278 | 24 | 0 | no | 1.370e-05 | no |
| 55 | satellite_FR.004 | 128 | 40 | 0 | no | 2.376e-06 | no |
| 53 | satellite_FR.004 | 128 | 40 | 0 | no | 2.377e-06 | no |
| 54 | satellite_FR.004 | 102 | 32 | 0 | no | 5.108e-07 | no |
| 52 | satellite_FR.004 | 102 | 32 | 0 | no | 5.108e-07 | no |
| 26 | satellite_FR.004 | 62 | 24 | 0 | no | 1.016e-05 | no |
| 24 | satellite_FR.004 | 62 | 24 | 0 | no | 1.016e-05 | no |
| 28 | satellite_FR.004 | 62 | 24 | 0 | no | 1.016e-05 | no |
| 22 | satellite_FR.004 | 62 | 24 | 0 | no | 1.016e-05 | no |
| 1 | satellite_FR.004 | 60 | 28 | 0 | no | 3.432e-05 | no |
| 7 | satellite_FR.004 | 60 | 28 | 0 | no | 3.562e-05 | no |
| 8 | satellite_FR.004 | 60 | 28 | 0 | no | 3.562e-05 | no |
| 6 | satellite_FR.004 | 60 | 28 | 0 | no | 3.562e-05 | no |
| 3 | satellite_FR.004 | 60 | 28 | 0 | no | 3.432e-05 | no |
| 5 | satellite_FR.004 | 60 | 28 | 0 | no | 3.562e-05 | no |
| 2 | satellite_FR.004 | 60 | 28 | 0 | no | 3.432e-05 | no |
| 4 | satellite_FR.004 | 60 | 28 | 0 | no | 3.432e-05 | no |
| 11 | satellite_FR.004 | 36 | 8 | 0 | no | 1.093e-05 | no |
| 10 | satellite_FR.004 | 36 | 8 | 0 | no | 1.093e-05 | no |
| 12 | satellite_FR.004 | 36 | 8 | 0 | no | 1.093e-05 | no |
| 9 | satellite_FR.004 | 36 | 8 | 0 | no | 1.092e-05 | no |
| 19 | satellite_FR.004 | 8 | 6 | 0 | no | 2.628e-07 | no |
| 21 | satellite_FR.004 | 8 | 6 | 0 | no | 2.630e-07 | no |
| 18 | satellite_FR.004 | 8 | 6 | 0 | no | 2.628e-07 | no |
| 16 | satellite_FR.004 | 8 | 6 | 0 | no | 2.630e-07 | no |
| 17 | satellite_FR.004 | 8 | 6 | 0 | no | 2.628e-07 | no |
| 15 | satellite_FR.004 | 8 | 6 | 0 | no | 2.630e-07 | no |
| 14 | satellite_FR.004 | 8 | 6 | 0 | no | 2.628e-07 | no |
| 20 | satellite_FR.004 | 8 | 6 | 0 | no | 2.630e-07 | no |

### Largest real openings (loops of non-zero area)

| Edges | Perimeter (m) | Area (m²) | Diameter (m) | Centre x, y, z (m) | Loop closed |
|---|---|---|---|---|---|
| 128 | 1.1093 | 9.790e-02 | 0.3534 | -0.000, 0.000, -0.152 | yes |
| 128 | 1.1093 | 9.790e-02 | 0.3534 | 0.000, -0.000, -0.297 | yes |
| 128 | 1.1085 | 9.760e-02 | 0.3531 | -0.000, -0.000, -0.149 | yes |
| 128 | 1.1085 | 9.760e-02 | 0.3531 | -0.000, -0.000, -0.305 | yes |
| 64 | 0.4847 | 1.868e-02 | 0.1544 | 0.150, -0.000, 0.025 | yes |
| 64 | 0.4847 | 1.868e-02 | 0.1544 | -0.000, 0.150, 0.025 | yes |
| 64 | 0.4847 | 1.868e-02 | 0.1544 | -0.150, 0.000, 0.025 | yes |
| 64 | 0.4847 | 1.868e-02 | 0.1544 | -0.000, -0.150, 0.025 | yes |
| 50 | 0.3915 | 1.194e-02 | 0.1237 | -0.000, -0.170, 0.023 | yes |
| 50 | 0.3915 | 1.194e-02 | 0.1237 | -0.170, 0.000, 0.023 | yes |
| 51 | 0.3915 | 1.194e-02 | 0.1237 | 0.170, 0.000, 0.022 | yes |
| 51 | 0.3915 | 1.194e-02 | 0.1237 | -0.000, 0.170, 0.022 | yes |
| 656 | 1.2139 | 1.070e-02 | 0.3878 | 0.128, 0.058, -0.037 | yes |
| 656 | 1.2139 | 1.070e-02 | 0.3878 | -0.128, -0.058, -0.037 | yes |
| 24 | 0.3424 | 7.001e-03 | 0.1220 | -0.017, -0.172, -0.108 | yes |

## Symmetries (distance of the transformed surface to the original, about the nose axis (+Z) through the centre of the extent across it)

Rule `surface`: accepted when 99.9 % of the area lies within 2.07 mm (0.1 x the shortest radar wavelength) and at most 0.5 % of the area lies beyond 1 mm. A symmetry whose image of the az / el grid falls between grid points (rotation 90 deg about the nose) is valid but saves no computation.

| Transform | Area beyond 1 mm | 99.9 % distance (area, mm) | Max distance (mm, information) | Accepted | Used |
|---|---|---|---|---|---|
| mirror el -> -el (plane nose / az 90) | 0.00 % | 0.54 | 2.68 | yes | yes |
| mirror az -> -az (plane nose / el 90) | 0.00 % | 0.54 | 2.68 | yes | yes |
| mirror az 90 <-> el 90 (diagonal plane) | 0.00 % | 0.62 | 2.67 | yes | yes |
| rotation 180 deg about the nose | 0.00 % | 0.25 | 0.90 | yes | yes |
| rotation 90 deg about the nose | 0.00 % | 0.63 | 2.67 | yes | yes |
| rotation 120 deg about the nose | 18.59 % | 54.27 | 59.63 | no | no |
| rotation 45 deg about the nose | 17.45 % | 61.57 | 68.23 | no | no |

## Repaired model

`models/FR_S0_repaired.obj`: 126858 vertices, 249734 triangles, one `o` block per source object; read back and identical to the repaired mesh (max vertex deviation 5e-10 m).
