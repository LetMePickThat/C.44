# S0 -- mesh US_B

Source: `models/US_B.obj` (unchanged); repaired model: `models/US_B_S0_repaired.obj`; SER_CALCULATOR 0.7.0; 2026-12-02 18:59.
OBJ frame = ship frame (nose +Z, az +90 +X, el +90 +Y), metres.

## Geometry

| Quantity | Value |
|---|---|
| Objects | 19 |
| Vertices read / after welding | 140421 / 268733 |
| Polygons read (by number of sides) | 3: 2814, 4: 130442, 5: 64, 6: 56, 7: 34, 8: 140, 10: 8, 13: 2, 17: 2, 21: 80, 22: 160, 24: 16, 32: 166 |
| Non-convex polygons (ear-clipped) | 76 |
| Non-planar polygons (deviation > 1e-05 m) / max deviation | 1713 / 0.000192 m |
| Triangles before / after cleaning | 275292 / 531906 |
| Extent x × y × z | 0.400 × 0.400 × 1.839 m (diagonal 1.924 m) |
| Total area (two-sided triangles counted once) | 8.3689 m² |
| Facet edges: median / 99 % / max | 0.00543 / 0.0748 / 0.785 m |
| λ S band (2.6–2.93 GHz) | 10.23–11.53 cm; kL = 105–118 |
| λ Ku band (13.5–14.5 GHz) | 2.07–2.22 cm; kL = 544–585 |

## Cleaning

| Defect | Count | Treatment |
|---|---|---|
| Triangles collapsed by welding | 0 | removed |
| Degenerate triangles (area < 1e-14 m²) | 0 | removed |
| Exact duplicates | 0 | removed |
| Back-to-back pairs (same vertices, opposite winding) | 790 | merged into one two-sided triangle |

## Refinement of the curved surfaces

Faces meeting at less than 30.0 deg refined until neighbouring normals differ by at most 2.8125 deg, edges shorter than 0.5 lambda_min left: 274502 -> 531906 triangles in 5 passes (edges split per pass: 44314, 35955, 24675, 18004, 5856). Surface moved by more than 1 mm from the source: 0.00 % of the area (0 m²); largest vertex displacement 1.0 mm.

## Topology (after welding, cleaning, orientation and refinement)

| Quantity | Value |
|---|---|
| Edges: total / boundary / 2 faces / more than 2 faces | 800210 / 4887 / 795141 / 182 |
| Inconsistent edges before / after orientation | 0 / 0 |
| Orientation conflicts left (non-orientable surface or edges > 2 faces) | 0 |
| Connected components: total / closed | 327 / 166 |
| Boundary loops: real openings / zero-width cracks | 234 / 1 |
| Two-sided triangles (merged back-to-back pairs) | 1366 |

### Components

| # | Objects | Triangles | Boundary edges | Edges > 2 faces | Closed | Signed volume (m³) | Flipped outward |
|---|---|---|---|---|---|---|---|
| 113 | USsatellite-P1, USsatellite-P1_Booster | 41410 | 32 | 96 | no | 2.463e-02 | no |
| 211 | USsatellite-P1, USsatellite-P1_Booster | 23374 | 16 | 96 | no | 1.891e-02 | no |
| 208 | USsatellite-P1, USsatellite-P1_Booster | 23374 | 16 | 96 | no | 1.891e-02 | no |
| 210 | USsatellite-P1, USsatellite-P1_Booster | 23374 | 16 | 96 | no | 1.891e-02 | no |
| 209 | USsatellite-P1, USsatellite-P1_Booster | 23374 | 16 | 96 | no | 1.891e-02 | no |
| 48 | USsatellite-P1 | 15814 | 64 | 0 | no | 1.460e-02 | no |
| 299 | USsatellite-P1_Booster | 10876 | 0 | 0 | yes | 1.117e-03 | no |
| 302 | USsatellite-P1_Booster | 10876 | 0 | 0 | yes | 1.117e-03 | no |
| 78 | USsatellite-P1 | 10638 | 128 | 0 | no | 2.696e-04 | no |
| 301 | USsatellite-P1_Booster | 10620 | 0 | 0 | yes | 1.117e-03 | no |
| 300 | USsatellite-P1_Booster | 10620 | 0 | 0 | yes | 1.117e-03 | no |
| 285 | Plane.003 | 10334 | 32 | 0 | no | 9.210e-04 | no |
| 72 | Plane | 10334 | 32 | 0 | no | 9.210e-04 | no |
| 251 | Plane.001 | 10334 | 32 | 0 | no | 9.210e-04 | no |
| 268 | Plane.002 | 10334 | 32 | 0 | no | 9.210e-04 | no |
| 314 | USsatellite-P1_Booster | 9618 | 8 | 0 | no | 3.085e-03 | no |
| 311 | USsatellite-P1_Booster | 9618 | 8 | 0 | no | 3.085e-03 | no |
| 312 | USsatellite-P1_Booster | 9618 | 8 | 0 | no | 3.085e-03 | no |
| 313 | USsatellite-P1_Booster | 9618 | 8 | 0 | no | 3.085e-03 | no |
| 56 | USsatellite-P1_Booster | 7050 | 32 | 0 | no | 4.857e-06 | no |
| 53 | USsatellite-P1_Booster | 7046 | 32 | 0 | no | 4.857e-06 | no |
| 55 | USsatellite-P1_Booster | 7044 | 56 | 0 | no | 4.854e-06 | no |
| 54 | USsatellite-P1_Booster | 7044 | 56 | 0 | no | 4.854e-06 | no |
| 58 | USsatellite-P1_Booster | 6634 | 32 | 0 | no | 5.313e-05 | no |
| 57 | USsatellite-P1_Booster | 6632 | 32 | 0 | no | 5.313e-05 | no |
| 59 | USsatellite-P1_Booster | 6630 | 32 | 0 | no | 5.313e-05 | no |
| 60 | USsatellite-P1_Booster | 6630 | 32 | 0 | no | 5.313e-05 | no |
| 252 | Plane.001 | 3360 | 48 | 0 | no | 2.569e-05 | no |
| 73 | Plane | 3360 | 48 | 0 | no | 2.569e-05 | no |
| 286 | Plane.003 | 3360 | 48 | 0 | no | 2.569e-05 | no |
| 269 | Plane.002 | 3360 | 48 | 0 | no | 2.569e-05 | no |
| 2 | USsatellite-P1 | 3000 | 0 | 12 | no | 3.510e-04 | no |
| 220 | USsatellite-P1 | 2908 | 24 | 0 | no | 8.486e-06 | no |
| 226 | USsatellite-P1 | 2898 | 24 | 0 | no | 8.487e-06 | no |
| 218 | USsatellite-P1 | 2808 | 24 | 0 | no | 8.490e-06 | no |
| 212 | USsatellite-P1 | 2808 | 24 | 0 | no | 8.490e-06 | no |
| 224 | USsatellite-P1 | 2776 | 24 | 0 | no | 8.489e-06 | no |
| 214 | USsatellite-P1 | 2744 | 24 | 0 | no | 8.489e-06 | no |
| 216 | USsatellite-P1 | 2744 | 24 | 0 | no | 8.489e-06 | no |
| 222 | USsatellite-P1 | 2744 | 24 | 0 | no | 8.489e-06 | no |
| 322 | Cylinder.010 | 2142 | 32 | 0 | no | 5.631e-06 | no |
| 321 | Cylinder.008 | 2142 | 32 | 0 | no | 5.631e-06 | no |
| 320 | Cylinder.006 | 2142 | 32 | 0 | no | 5.631e-06 | no |
| 319 | Cylinder.004 | 2142 | 32 | 0 | no | 5.631e-06 | no |
| 3 | USsatellite-P1 | 2036 | 452 | 0 | no | 3.177e-04 | no |
| 298 | USsatellite-P1_Booster | 1970 | 24 | 0 | no | 1.638e-05 | no |
| 297 | USsatellite-P1_Booster | 1968 | 24 | 0 | no | 1.637e-05 | no |
| 294 | USsatellite-P1_Booster | 1964 | 24 | 0 | no | 1.637e-05 | no |
| 293 | USsatellite-P1_Booster | 1944 | 24 | 0 | no | 1.637e-05 | no |
| 296 | USsatellite-P1_Booster | 1920 | 24 | 0 | no | 1.637e-05 | no |
| 291 | USsatellite-P1_Booster | 1898 | 24 | 0 | no | 1.636e-05 | no |
| 295 | USsatellite-P1_Booster | 1878 | 24 | 0 | no | 1.636e-05 | no |
| 292 | USsatellite-P1_Booster | 1878 | 24 | 0 | no | 1.636e-05 | no |
| 223 | USsatellite-P1 | 1754 | 24 | 0 | no | 1.643e-05 | no |
| 221 | USsatellite-P1 | 1744 | 24 | 0 | no | 1.639e-05 | no |
| 225 | USsatellite-P1 | 1728 | 24 | 0 | no | 1.643e-05 | no |
| 219 | USsatellite-P1 | 1726 | 24 | 0 | no | 1.639e-05 | no |
| 213 | USsatellite-P1 | 1726 | 24 | 0 | no | 1.639e-05 | no |
| 227 | USsatellite-P1 | 1726 | 24 | 0 | no | 1.639e-05 | no |
| 104 | USsatellite-P1 | 1696 | 32 | 0 | no | 1.293e-04 | no |
| 288 | Cylinder.009 | 1694 | 32 | 0 | no | 1.167e-05 | no |
| 271 | Cylinder.007 | 1694 | 32 | 0 | no | 1.167e-05 | no |
| 254 | Cylinder.005 | 1694 | 32 | 0 | no | 1.167e-05 | no |
| 237 | Cylinder.003 | 1694 | 32 | 0 | no | 1.167e-05 | no |
| 215 | USsatellite-P1 | 1686 | 24 | 0 | no | 1.641e-05 | no |
| 217 | USsatellite-P1 | 1686 | 24 | 0 | no | 1.641e-05 | no |
| 165 | USsatellite-P1 | 1536 | 96 | 0 | no | 3.341e-06 | no |
| 164 | USsatellite-P1 | 1536 | 96 | 0 | no | 3.341e-06 | no |
| 167 | USsatellite-P1 | 1536 | 96 | 0 | no | 3.341e-06 | no |
| 166 | USsatellite-P1 | 1536 | 96 | 0 | no | 3.341e-06 | no |
| 231 | USsatellite-P1 | 1502 | 32 | 0 | no | 3.370e-07 | no |
| 232 | USsatellite-P1 | 1502 | 32 | 0 | no | 3.370e-07 | no |
| 235 | USsatellite-P1 | 1502 | 32 | 0 | no | 3.370e-07 | no |
| 234 | USsatellite-P1 | 1502 | 32 | 0 | no | 3.370e-07 | no |
| 230 | USsatellite-P1 | 1502 | 32 | 0 | no | 3.370e-07 | no |
| 229 | USsatellite-P1 | 1502 | 32 | 0 | no | 3.370e-07 | no |
| 233 | USsatellite-P1 | 1502 | 32 | 0 | no | 3.370e-07 | no |
| 228 | USsatellite-P1 | 1502 | 32 | 0 | no | 3.370e-07 | no |
| 129 | USsatellite-P1 | 1152 | 0 | 0 | yes | 1.291e-06 | no |
| 155 | USsatellite-P1 | 1152 | 0 | 0 | yes | 1.291e-06 | no |
| 141 | USsatellite-P1 | 1152 | 0 | 0 | yes | 1.291e-06 | no |
| 135 | USsatellite-P1 | 1152 | 0 | 0 | yes | 1.291e-06 | no |
| 304 | USsatellite-P1_Booster | 1030 | 32 | 0 | no | 4.699e-05 | no |
| 305 | USsatellite-P1_Booster | 1030 | 32 | 0 | no | 4.699e-05 | no |
| 306 | USsatellite-P1_Booster | 1030 | 32 | 0 | no | 4.702e-05 | no |
| 303 | USsatellite-P1_Booster | 1030 | 32 | 0 | no | 4.702e-05 | no |
| 140 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 139 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 149 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 132 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 137 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.692e-08 | no |
| 134 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 138 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 161 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 162 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 163 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 154 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 153 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 152 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 159 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 156 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.693e-08 | no |
| 157 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 158 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 142 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.693e-08 | no |
| 143 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 144 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 145 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 146 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.693e-08 | no |
| 147 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 131 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.693e-08 | no |
| 127 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 126 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 151 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.693e-08 | no |
| 148 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 128 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 133 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 160 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.693e-08 | no |
| 125 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.692e-08 | no |
| 270 | Cylinder.007 | 704 | 64 | 0 | no | 4.112e-06 | no |
| 253 | Cylinder.005 | 704 | 64 | 0 | no | 4.112e-06 | no |
| 236 | Cylinder.003 | 704 | 64 | 0 | no | 4.112e-06 | no |
| 287 | Cylinder.009 | 704 | 64 | 0 | no | 4.112e-06 | no |
| 9 | USsatellite-P1 | 628 | 10 | 0 | no | 1.213e-05 | no |
| 8 | USsatellite-P1 | 628 | 10 | 0 | no | 1.213e-05 | no |
| 11 | USsatellite-P1 | 628 | 10 | 0 | no | 1.213e-05 | no |
| 10 | USsatellite-P1 | 628 | 10 | 0 | no | 1.213e-05 | no |
| 316 | satellite_Booster.001 | 529 | 113 | 0 | no | 9.731e-06 | no |
| 318 | satellite_Booster.001 | 519 | 113 | 0 | no | 8.778e-06 | no |
| 183 | USsatellite-P1 | 466 | 0 | 0 | yes | 7.097e-06 | no |
| 168 | USsatellite-P1 | 466 | 0 | 0 | yes | 7.097e-06 | no |
| 193 | USsatellite-P1 | 466 | 0 | 0 | yes | 7.097e-06 | no |
| 198 | USsatellite-P1 | 466 | 0 | 0 | yes | 7.096e-06 | no |
| 195 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 191 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 186 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 185 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 196 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 207 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 184 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.409e-06 | no |
| 190 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 188 | USsatellite-P1 | 462 | 0 | 0 | yes | 7.097e-06 | no |
| 189 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.409e-06 | no |
| 177 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 178 | USsatellite-P1 | 462 | 0 | 0 | yes | 7.097e-06 | no |
| 182 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 181 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 187 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 197 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 192 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 194 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.409e-06 | no |
| 180 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 179 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.409e-06 | no |
| 171 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 174 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.409e-06 | no |
| 173 | USsatellite-P1 | 462 | 0 | 0 | yes | 7.097e-06 | no |
| 172 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 169 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.409e-06 | no |
| 170 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 176 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 175 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 203 | USsatellite-P1 | 462 | 0 | 0 | yes | 7.097e-06 | no |
| 201 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 204 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.409e-06 | no |
| 202 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 200 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 206 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 205 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.970e-06 | no |
| 199 | USsatellite-P1 | 462 | 0 | 0 | yes | 1.409e-06 | no |
| 0 | USsatellite-P1 | 460 | 0 | 0 | yes | 6.458e-03 | no |
| 325 | Cylinder.008 | 448 | 64 | 0 | no | 1.157e-06 | no |
| 323 | Cylinder.004 | 448 | 64 | 0 | no | 1.157e-06 | no |
| 324 | Cylinder.006 | 448 | 64 | 0 | no | 1.157e-06 | no |
| 326 | Cylinder.010 | 448 | 64 | 0 | no | 1.157e-06 | no |
| 47 | USsatellite-P1 | 440 | 32 | 0 | no | 3.941e-08 | no |
| 45 | USsatellite-P1 | 440 | 32 | 0 | no | 3.941e-08 | no |
| 46 | USsatellite-P1 | 440 | 32 | 0 | no | 3.941e-08 | no |
| 44 | USsatellite-P1 | 440 | 32 | 0 | no | 3.943e-08 | no |
| 317 | satellite_Booster.001 | 438 | 150 | 0 | no | 1.048e-03 | no |
| 5 | USsatellite-P1 | 436 | 10 | 0 | no | 1.284e-06 | no |
| 6 | USsatellite-P1 | 436 | 10 | 0 | no | 1.284e-06 | no |
| 7 | USsatellite-P1 | 436 | 10 | 0 | no | 1.284e-06 | no |
| 4 | USsatellite-P1 | 436 | 10 | 0 | no | 1.284e-06 | no |
| 315 | satellite_Booster.001 | 352 | 54 | 0 | no | 3.396e-05 | no |
| 71 | Plane | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 243 | Plane.001 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 69 | Plane | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 265 | Plane.002 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 241 | Plane.001 | 252 | 0 | 0 | yes | 9.993e-08 | no |
| 248 | Plane.001 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 246 | Plane.001 | 252 | 0 | 0 | yes | 9.997e-08 | no |
| 250 | Plane.001 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 267 | Plane.002 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 245 | Plane.001 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 260 | Plane.002 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 258 | Plane.002 | 252 | 0 | 0 | yes | 9.997e-08 | no |
| 262 | Plane.002 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 280 | Plane.003 | 252 | 0 | 0 | yes | 9.997e-08 | no |
| 282 | Plane.003 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 284 | Plane.003 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 275 | Plane.003 | 252 | 0 | 0 | yes | 9.993e-08 | no |
| 62 | Plane | 252 | 0 | 0 | yes | 9.993e-08 | no |
| 279 | Plane.003 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 67 | Plane | 252 | 0 | 0 | yes | 9.997e-08 | no |
| 263 | Plane.002 | 252 | 0 | 0 | yes | 9.997e-08 | no |
| 66 | Plane | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 64 | Plane | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 277 | Plane.003 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 1 | USsatellite-P1 | 250 | 25 | 9 | no | 1.064e-04 | no |
| 34 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.175e-09 | no |
| 33 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 32 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.175e-09 | no |
| 31 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 38 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.163e-09 | no |
| 37 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 36 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.163e-09 | no |
| 35 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 23 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 24 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.177e-09 | no |
| 25 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 26 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.177e-09 | no |
| 30 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.163e-09 | no |
| 29 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 28 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.162e-09 | no |
| 27 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 19 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 20 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.163e-09 | no |
| 21 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 22 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.163e-09 | no |
| 15 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 16 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.175e-09 | no |
| 17 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 18 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.175e-09 | no |
| 12 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.162e-09 | no |
| 13 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 14 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.162e-09 | no |
| 41 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 40 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.176e-09 | no |
| 42 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.177e-09 | no |
| 39 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 43 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 264 | Plane.002 | 188 | 0 | 0 | yes | 1.185e-07 | no |
| 281 | Plane.003 | 188 | 0 | 0 | yes | 1.185e-07 | no |
| 276 | Plane.003 | 188 | 0 | 0 | yes | 1.185e-07 | no |
| 242 | Plane.001 | 188 | 0 | 0 | yes | 1.185e-07 | no |
| 259 | Plane.002 | 188 | 0 | 0 | yes | 1.185e-07 | no |
| 247 | Plane.001 | 188 | 0 | 0 | yes | 1.185e-07 | no |
| 68 | Plane | 188 | 0 | 0 | yes | 1.185e-07 | no |
| 63 | Plane | 188 | 0 | 0 | yes | 1.185e-07 | no |
| 70 | Plane | 158 | 32 | 0 | no | 9.590e-08 | no |
| 266 | Plane.002 | 158 | 32 | 0 | no | 9.590e-08 | no |
| 278 | Plane.003 | 158 | 32 | 0 | no | 9.590e-08 | no |
| 65 | Plane | 158 | 32 | 0 | no | 9.590e-08 | no |
| 283 | Plane.003 | 158 | 32 | 0 | no | 9.590e-08 | no |
| 244 | Plane.001 | 158 | 32 | 0 | no | 9.590e-08 | no |
| 261 | Plane.002 | 158 | 32 | 0 | no | 9.590e-08 | no |
| 249 | Plane.001 | 158 | 32 | 0 | no | 9.590e-08 | no |
| 81 | USsatellite-P1 | 116 | 0 | 0 | yes | 3.927e-07 | no |
| 307 | USsatellite-P1_Booster | 70 | 0 | 12 | no | 4.598e-04 | no |
| 309 | USsatellite-P1_Booster | 70 | 0 | 12 | no | 4.597e-04 | no |
| 308 | USsatellite-P1_Booster | 70 | 0 | 12 | no | 4.596e-04 | no |
| 310 | USsatellite-P1_Booster | 70 | 0 | 12 | no | 4.597e-04 | no |
| 49 | USsatellite-P1 | 58 | 28 | 0 | no | 5.535e-06 | no |
| 50 | USsatellite-P1 | 58 | 28 | 0 | no | 5.535e-06 | no |
| 52 | USsatellite-P1 | 58 | 28 | 0 | no | 5.535e-06 | no |
| 51 | USsatellite-P1 | 58 | 28 | 0 | no | 5.535e-06 | no |
| 95 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 99 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 96 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 103 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 88 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 102 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 91 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 101 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 93 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 90 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 94 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 92 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 98 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 100 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 97 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 89 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 61 | Plane | 52 | 0 | 0 | yes | 1.917e-05 | no |
| 257 | Plane.002 | 52 | 0 | 0 | yes | 1.917e-05 | no |
| 240 | Plane.001 | 52 | 0 | 0 | yes | 1.917e-05 | no |
| 274 | Plane.003 | 52 | 0 | 0 | yes | 1.917e-05 | no |
| 150 | USsatellite-P1 | 40 | 12 | 0 | no | 8.274e-06 | no |
| 136 | USsatellite-P1 | 40 | 12 | 0 | no | 8.274e-06 | no |
| 124 | USsatellite-P1 | 40 | 12 | 0 | no | 8.274e-06 | no |
| 130 | USsatellite-P1 | 40 | 12 | 0 | no | 8.274e-06 | no |
| 75 | USsatellite-P1 | 38 | 8 | 0 | no | 2.531e-06 | no |
| 77 | USsatellite-P1 | 38 | 8 | 0 | no | 2.531e-06 | no |
| 76 | USsatellite-P1 | 38 | 8 | 0 | no | 2.531e-06 | no |
| 74 | USsatellite-P1 | 38 | 8 | 0 | no | 2.531e-06 | no |
| 117 | USsatellite-P1 | 32 | 0 | 0 | yes | 6.333e-07 | no |
| 121 | USsatellite-P1 | 32 | 0 | 0 | yes | 6.333e-07 | no |
| 120 | USsatellite-P1 | 32 | 0 | 0 | yes | 6.335e-07 | no |
| 119 | USsatellite-P1 | 32 | 0 | 0 | yes | 6.334e-07 | no |
| 115 | USsatellite-P1 | 32 | 0 | 0 | yes | 6.335e-07 | no |
| 116 | USsatellite-P1 | 32 | 0 | 0 | yes | 6.336e-07 | no |
| 114 | USsatellite-P1 | 32 | 0 | 0 | yes | 6.336e-07 | no |
| 118 | USsatellite-P1 | 32 | 0 | 0 | yes | 6.335e-07 | no |
| 79 | USsatellite-P1 | 28 | 0 | 0 | yes | 3.012e-08 | no |
| 87 | USsatellite-P1 | 28 | 0 | 0 | yes | 3.451e-08 | no |
| 84 | USsatellite-P1 | 28 | 0 | 0 | yes | 3.012e-08 | no |
| 80 | USsatellite-P1 | 28 | 0 | 0 | yes | 3.012e-08 | no |
| 86 | USsatellite-P1 | 28 | 0 | 0 | yes | 3.451e-08 | no |
| 83 | USsatellite-P1 | 28 | 0 | 0 | yes | 3.451e-08 | no |
| 85 | USsatellite-P1 | 28 | 0 | 0 | yes | 3.012e-08 | no |
| 82 | USsatellite-P1 | 28 | 0 | 0 | yes | 3.451e-08 | no |
| 111 | USsatellite-P1 | 22 | 8 | 0 | no | 1.023e-06 | no |
| 107 | USsatellite-P1 | 22 | 8 | 0 | no | 1.100e-07 | no |
| 108 | USsatellite-P1 | 22 | 8 | 0 | no | 1.101e-07 | no |
| 105 | USsatellite-P1 | 22 | 8 | 0 | no | 1.100e-07 | no |
| 112 | USsatellite-P1 | 22 | 8 | 0 | no | 1.023e-06 | no |
| 109 | USsatellite-P1 | 22 | 8 | 0 | no | 1.023e-06 | no |
| 106 | USsatellite-P1 | 22 | 8 | 0 | no | 1.101e-07 | no |
| 110 | USsatellite-P1 | 22 | 8 | 0 | no | 1.023e-06 | no |
| 123 | USsatellite-P1 | 16 | 6 | 0 | no | 4.561e-06 | no |
| 122 | USsatellite-P1 | 16 | 6 | 0 | no | 4.561e-06 | no |
| 255 | Cube.003 | 14 | 4 | 0 | no | 1.363e-06 | no |
| 239 | Cube | 14 | 4 | 0 | no | 1.371e-06 | no |
| 256 | Cube.003 | 14 | 4 | 0 | no | 1.371e-06 | no |
| 238 | Cube | 14 | 4 | 0 | no | 1.363e-06 | no |
| 289 | Cube.005 | 14 | 4 | 0 | no | 1.363e-06 | no |
| 290 | Cube.005 | 14 | 4 | 0 | no | 1.371e-06 | no |
| 272 | Cube.004 | 14 | 4 | 0 | no | 1.363e-06 | no |
| 273 | Cube.004 | 14 | 4 | 0 | no | 1.371e-06 | no |

### Largest real openings (loops of non-zero area)

| Edges | Perimeter (m) | Area (m²) | Diameter (m) | Centre x, y, z (m) | Loop closed |
|---|---|---|---|---|---|
| 128 | 0.6900 | 3.788e-02 | 0.2197 | 0.000, -0.000, 0.397 | yes |
| 64 | 0.6869 | 3.699e-02 | 0.2213 | -0.000, -0.000, 0.279 | yes |
| 150 | 1.0782 | 1.699e-02 | 0.2475 | 0.012, -0.060, -0.676 | yes |
| 116 | 0.4364 | 1.411e-02 | 0.1496 | 0.112, -0.000, 0.337 | yes |
| 113 | 0.5518 | 5.213e-03 | 0.2016 | 0.113, -0.015, -0.811 | yes |
| 8 | 0.4135 | 4.665e-03 | 0.1826 | -0.057, -0.057, -0.105 | yes |
| 8 | 0.4135 | 4.665e-03 | 0.1826 | -0.057, 0.057, -0.105 | yes |
| 8 | 0.4135 | 4.665e-03 | 0.1826 | 0.057, -0.057, -0.105 | yes |
| 8 | 0.4135 | 4.665e-03 | 0.1826 | 0.057, 0.057, -0.105 | yes |
| 8 | 0.4135 | 4.665e-03 | 0.1826 | 0.057, -0.057, -0.902 | yes |
| 8 | 0.4135 | 4.665e-03 | 0.1826 | 0.057, 0.057, -0.902 | yes |
| 8 | 0.4135 | 4.665e-03 | 0.1826 | -0.057, -0.057, -0.902 | yes |
| 8 | 0.4135 | 4.665e-03 | 0.1826 | -0.057, 0.057, -0.902 | yes |
| 113 | 0.4712 | 4.375e-03 | 0.1672 | -0.113, 0.015, -0.815 | yes |
| 54 | 0.4379 | 3.594e-03 | 0.1723 | 0.091, 0.000, -0.565 | yes |

Zero-width cracks: 1, total perimeter 0.012 m, longest 0.012 m (T-junctions or unwelded seams; no effect in PO as long as both edges stay joined).

## Symmetries (distance of the transformed surface to the original, about the nose axis (+Z) through the centre of the extent across it)

Rule `surface`: accepted when 99.9 % of the area lies within 2.07 mm (0.1 x the shortest radar wavelength) and at most 0.5 % of the area lies beyond 1 mm. A symmetry whose image of the az / el grid falls between grid points (rotation 90 deg about the nose) is valid but saves no computation.

| Transform | Area beyond 1 mm | 99.9 % distance (area, mm) | Max distance (mm, information) | Accepted | Used |
|---|---|---|---|---|---|
| mirror el -> -el (plane nose / az 90) | 0.00 % | 0.40 | 0.95 | yes | yes |
| mirror az -> -az (plane nose / el 90) | 1.40 % | 26.21 | 46.73 | no | no |
| mirror az 90 <-> el 90 (diagonal plane) | 3.33 % | 77.99 | 90.89 | no | no |
| rotation 180 deg about the nose | 1.40 % | 26.21 | 46.73 | no | no |
| rotation 90 deg about the nose | 3.33 % | 77.99 | 90.89 | no | no |
| rotation 120 deg about the nose | 83.35 % | 95.99 | 97.66 | no | no |
| rotation 45 deg about the nose | 79.82 % | 113.07 | 118.29 | no | no |

## Repaired model

`models/US_B_S0_repaired.obj`: 268733 vertices, 531906 triangles, one `o` block per source object; read back and identical to the repaired mesh (max vertex deviation 5e-09 m).
