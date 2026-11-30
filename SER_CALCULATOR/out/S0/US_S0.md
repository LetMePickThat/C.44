# S0 -- mesh US

Source: `models/US.obj` (unchanged); repaired model: `models/US_S0_repaired.obj`; SER_CALCULATOR 0.4.0; 2026-11-30 21:38.
OBJ frame (Y-up, nose +Y), metres.

## Geometry

| Quantity | Value |
|---|---|
| Objects | 17 |
| Vertices read / after welding | 85982 / 85982 |
| Polygons read (by number of sides) | 3: 1730, 4: 77537, 5: 64, 6: 56, 7: 34, 8: 140, 10: 8, 13: 2, 17: 2, 21: 80, 22: 160, 24: 16, 32: 136 |
| Non-convex polygons (ear-clipped) | 76 |
| Non-planar polygons (deviation > 1e-05 m) / max deviation | 1602 / 0.000192 m |
| Triangles before / after cleaning | 167498 / 167498 |
| Extent x × y × z | 0.917 × 1.035 × 0.917 m (diagonal 1.659 m) |
| Total area (two-sided triangles counted once) | 3.4837 m² |
| Facet edges: median / 99 % / max | 0.00161 / 0.0724 / 0.217 m |
| λ band S (2.6–2.93 GHz) | 10.23–11.53 cm; kL = 90–102 |
| λ band Ku (13.5–14.5 GHz) | 2.07–2.22 cm; kL = 470–504 |

## Cleaning

| Defect | Count | Treatment |
|---|---|---|
| Triangles collapsed by welding | 0 | removed |
| Degenerate triangles (area < 1e-14 m²) | 0 | removed |
| Exact duplicates | 0 | removed |
| Back-to-back pairs (same vertices, opposite winding) | 0 | merged into one two-sided triangle |

## Topology (after welding, cleaning and orientation)

| Quantity | Value |
|---|---|
| Edges: total / boundary / 2 faces / more than 2 faces | 253080 / 3673 / 249402 / 5 |
| Inconsistent edges before / after orientation | 0 / 0 |
| Orientation conflicts left (non-orientable surface or edges > 2 faces) | 0 |
| Connected components: total / closed | 291 / 162 |
| Boundary loops: real openings / zero-width cracks | 182 / 1 |
| Two-sided triangles (merged back-to-back pairs) | 0 |

### Components

| # | Objects | Triangles | Boundary edges | Edges > 2 faces | Closed | Signed volume (m³) | Flipped outward |
|---|---|---|---|---|---|---|---|
| 48 | USsatellite-P1 | 7864 | 64 | 0 | no | 1.348e-02 | no |
| 65 | Plane | 3360 | 48 | 0 | no | 2.569e-05 | no |
| 246 | Plane.001 | 3360 | 48 | 0 | no | 2.569e-05 | no |
| 284 | Plane.003 | 3360 | 48 | 0 | no | 2.569e-05 | no |
| 265 | Plane.002 | 3360 | 48 | 0 | no | 2.569e-05 | no |
| 264 | Plane.002 | 2974 | 32 | 0 | no | 9.254e-04 | no |
| 245 | Plane.001 | 2974 | 32 | 0 | no | 9.254e-04 | no |
| 64 | Plane | 2974 | 32 | 0 | no | 9.254e-04 | no |
| 283 | Plane.003 | 2974 | 32 | 0 | no | 9.254e-04 | no |
| 70 | USsatellite-P1 | 2654 | 32 | 0 | no | 1.968e-04 | no |
| 218 | USsatellite-P1 | 2184 | 24 | 0 | no | 8.444e-06 | no |
| 216 | USsatellite-P1 | 2184 | 24 | 0 | no | 8.444e-06 | no |
| 210 | USsatellite-P1 | 2184 | 24 | 0 | no | 8.444e-06 | no |
| 214 | USsatellite-P1 | 2184 | 24 | 0 | no | 8.444e-06 | no |
| 204 | USsatellite-P1 | 2184 | 24 | 0 | no | 8.444e-06 | no |
| 206 | USsatellite-P1 | 2184 | 24 | 0 | no | 8.444e-06 | no |
| 208 | USsatellite-P1 | 2184 | 24 | 0 | no | 8.444e-06 | no |
| 212 | USsatellite-P1 | 2184 | 24 | 0 | no | 8.444e-06 | no |
| 3 | USsatellite-P1 | 2036 | 452 | 0 | no | 3.177e-04 | no |
| 2 | USsatellite-P1 | 1984 | 0 | 8 | no | 3.499e-04 | no |
| 200 | USsatellite-P1 | 1652 | 8 | 0 | no | 9.389e-03 | no |
| 203 | USsatellite-P1 | 1652 | 8 | 0 | no | 9.389e-03 | no |
| 201 | USsatellite-P1 | 1652 | 8 | 0 | no | 9.389e-03 | no |
| 202 | USsatellite-P1 | 1652 | 8 | 0 | no | 9.389e-03 | no |
| 158 | USsatellite-P1 | 1536 | 96 | 0 | no | 3.341e-06 | no |
| 159 | USsatellite-P1 | 1536 | 96 | 0 | no | 3.341e-06 | no |
| 157 | USsatellite-P1 | 1536 | 96 | 0 | no | 3.341e-06 | no |
| 156 | USsatellite-P1 | 1536 | 96 | 0 | no | 3.341e-06 | no |
| 220 | USsatellite-P1 | 1502 | 32 | 0 | no | 3.370e-07 | no |
| 226 | USsatellite-P1 | 1502 | 32 | 0 | no | 3.370e-07 | no |
| 223 | USsatellite-P1 | 1502 | 32 | 0 | no | 3.370e-07 | no |
| 225 | USsatellite-P1 | 1502 | 32 | 0 | no | 3.370e-07 | no |
| 227 | USsatellite-P1 | 1502 | 32 | 0 | no | 3.370e-07 | no |
| 222 | USsatellite-P1 | 1502 | 32 | 0 | no | 3.370e-07 | no |
| 221 | USsatellite-P1 | 1502 | 32 | 0 | no | 3.370e-07 | no |
| 224 | USsatellite-P1 | 1502 | 32 | 0 | no | 3.370e-07 | no |
| 209 | USsatellite-P1 | 1440 | 24 | 0 | no | 1.637e-05 | no |
| 211 | USsatellite-P1 | 1440 | 24 | 0 | no | 1.637e-05 | no |
| 217 | USsatellite-P1 | 1440 | 24 | 0 | no | 1.637e-05 | no |
| 213 | USsatellite-P1 | 1440 | 24 | 0 | no | 1.637e-05 | no |
| 215 | USsatellite-P1 | 1440 | 24 | 0 | no | 1.637e-05 | no |
| 207 | USsatellite-P1 | 1440 | 24 | 0 | no | 1.637e-05 | no |
| 205 | USsatellite-P1 | 1440 | 24 | 0 | no | 1.637e-05 | no |
| 219 | USsatellite-P1 | 1440 | 24 | 0 | no | 1.637e-05 | no |
| 127 | USsatellite-P1 | 1152 | 0 | 0 | yes | 1.291e-06 | no |
| 121 | USsatellite-P1 | 1152 | 0 | 0 | yes | 1.291e-06 | no |
| 147 | USsatellite-P1 | 1152 | 0 | 0 | yes | 1.291e-06 | no |
| 133 | USsatellite-P1 | 1152 | 0 | 0 | yes | 1.291e-06 | no |
| 96 | USsatellite-P1 | 928 | 32 | 0 | no | 1.222e-04 | no |
| 135 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 132 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 134 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.693e-08 | no |
| 129 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.692e-08 | no |
| 138 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.693e-08 | no |
| 137 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 136 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 130 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 118 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 119 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 131 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 117 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.692e-08 | no |
| 123 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.693e-08 | no |
| 143 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.693e-08 | no |
| 152 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.693e-08 | no |
| 155 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 151 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 141 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 140 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 139 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 145 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 146 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 148 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.693e-08 | no |
| 153 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 154 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 150 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 149 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 125 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 124 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 126 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 144 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 120 | USsatellite-P1 | 896 | 0 | 0 | yes | 9.689e-08 | no |
| 105 | USsatellite-P1 | 606 | 32 | 0 | no | 1.911e-05 | no |
| 266 | Cylinder.007 | 576 | 64 | 0 | no | 4.103e-06 | no |
| 285 | Cylinder.009 | 576 | 64 | 0 | no | 4.103e-06 | no |
| 228 | Cylinder.003 | 576 | 64 | 0 | no | 4.103e-06 | no |
| 247 | Cylinder.005 | 576 | 64 | 0 | no | 4.103e-06 | no |
| 248 | Cylinder.005 | 542 | 32 | 0 | no | 1.013e-05 | no |
| 267 | Cylinder.007 | 542 | 32 | 0 | no | 1.013e-05 | no |
| 286 | Cylinder.009 | 542 | 32 | 0 | no | 1.013e-05 | no |
| 229 | Cylinder.003 | 542 | 32 | 0 | no | 1.013e-05 | no |
| 0 | USsatellite-P1 | 460 | 0 | 0 | yes | 6.458e-03 | no |
| 44 | USsatellite-P1 | 440 | 32 | 0 | no | 3.943e-08 | no |
| 45 | USsatellite-P1 | 440 | 32 | 0 | no | 3.941e-08 | no |
| 47 | USsatellite-P1 | 440 | 32 | 0 | no | 3.941e-08 | no |
| 46 | USsatellite-P1 | 440 | 32 | 0 | no | 3.941e-08 | no |
| 9 | USsatellite-P1 | 396 | 10 | 0 | no | 1.179e-05 | no |
| 7 | USsatellite-P1 | 396 | 10 | 0 | no | 1.268e-06 | no |
| 4 | USsatellite-P1 | 396 | 10 | 0 | no | 1.268e-06 | no |
| 6 | USsatellite-P1 | 396 | 10 | 0 | no | 1.268e-06 | no |
| 5 | USsatellite-P1 | 396 | 10 | 0 | no | 1.268e-06 | no |
| 10 | USsatellite-P1 | 396 | 10 | 0 | no | 1.179e-05 | no |
| 8 | USsatellite-P1 | 396 | 10 | 0 | no | 1.179e-05 | no |
| 11 | USsatellite-P1 | 396 | 10 | 0 | no | 1.179e-05 | no |
| 278 | Plane.003 | 252 | 0 | 0 | yes | 9.997e-08 | no |
| 275 | Plane.003 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 277 | Plane.003 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 282 | Plane.003 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 280 | Plane.003 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 273 | Plane.003 | 252 | 0 | 0 | yes | 9.993e-08 | no |
| 259 | Plane.002 | 252 | 0 | 0 | yes | 9.997e-08 | no |
| 261 | Plane.002 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 263 | Plane.002 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 258 | Plane.002 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 244 | Plane.001 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 239 | Plane.001 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 240 | Plane.001 | 252 | 0 | 0 | yes | 9.997e-08 | no |
| 242 | Plane.001 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 237 | Plane.001 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 58 | Plane | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 63 | Plane | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 254 | Plane.002 | 252 | 0 | 0 | yes | 9.997e-08 | no |
| 61 | Plane | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 56 | Plane | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 54 | Plane | 252 | 0 | 0 | yes | 9.993e-08 | no |
| 235 | Plane.001 | 252 | 0 | 0 | yes | 9.993e-08 | no |
| 256 | Plane.002 | 252 | 0 | 0 | yes | 5.229e-08 | no |
| 59 | Plane | 252 | 0 | 0 | yes | 9.997e-08 | no |
| 1 | USsatellite-P1 | 250 | 25 | 9 | no | 1.064e-04 | no |
| 192 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 191 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.408e-06 | no |
| 190 | USsatellite-P1 | 248 | 0 | 0 | yes | 7.091e-06 | no |
| 189 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 188 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 187 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 186 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.408e-06 | no |
| 185 | USsatellite-P1 | 248 | 0 | 0 | yes | 7.091e-06 | no |
| 184 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 193 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 194 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 172 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 173 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 174 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 175 | USsatellite-P1 | 248 | 0 | 0 | yes | 7.091e-06 | no |
| 164 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 177 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 178 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 179 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 180 | USsatellite-P1 | 248 | 0 | 0 | yes | 7.091e-06 | no |
| 160 | USsatellite-P1 | 248 | 0 | 0 | yes | 7.091e-06 | no |
| 199 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 195 | USsatellite-P1 | 248 | 0 | 0 | yes | 7.091e-06 | no |
| 196 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.408e-06 | no |
| 198 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 197 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 163 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 161 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.408e-06 | no |
| 165 | USsatellite-P1 | 248 | 0 | 0 | yes | 7.091e-06 | no |
| 166 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.408e-06 | no |
| 167 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 162 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 169 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 170 | USsatellite-P1 | 248 | 0 | 0 | yes | 7.091e-06 | no |
| 171 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.408e-06 | no |
| 176 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.408e-06 | no |
| 181 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.408e-06 | no |
| 182 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 183 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 168 | USsatellite-P1 | 248 | 0 | 0 | yes | 1.970e-06 | no |
| 32 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.175e-09 | no |
| 31 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 30 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.163e-09 | no |
| 29 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 43 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 42 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.177e-09 | no |
| 41 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 35 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 40 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.176e-09 | no |
| 38 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.163e-09 | no |
| 37 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 36 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.163e-09 | no |
| 28 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.162e-09 | no |
| 27 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 26 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.177e-09 | no |
| 25 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 24 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.177e-09 | no |
| 23 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 22 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.163e-09 | no |
| 39 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 13 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 14 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.162e-09 | no |
| 15 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 12 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.162e-09 | no |
| 16 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.175e-09 | no |
| 34 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.175e-09 | no |
| 33 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 21 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 20 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.163e-09 | no |
| 19 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 18 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.175e-09 | no |
| 17 | USsatellite-P1 | 220 | 0 | 0 | yes | 4.169e-09 | no |
| 60 | Plane | 188 | 0 | 0 | yes | 1.185e-07 | no |
| 236 | Plane.001 | 188 | 0 | 0 | yes | 1.185e-07 | no |
| 55 | Plane | 188 | 0 | 0 | yes | 1.185e-07 | no |
| 274 | Plane.003 | 188 | 0 | 0 | yes | 1.185e-07 | no |
| 260 | Plane.002 | 188 | 0 | 0 | yes | 1.185e-07 | no |
| 279 | Plane.003 | 188 | 0 | 0 | yes | 1.185e-07 | no |
| 241 | Plane.001 | 188 | 0 | 0 | yes | 1.185e-07 | no |
| 255 | Plane.002 | 188 | 0 | 0 | yes | 1.185e-07 | no |
| 281 | Plane.003 | 158 | 32 | 0 | no | 9.590e-08 | no |
| 243 | Plane.001 | 158 | 32 | 0 | no | 9.590e-08 | no |
| 62 | Plane | 158 | 32 | 0 | no | 9.590e-08 | no |
| 238 | Plane.001 | 158 | 32 | 0 | no | 9.590e-08 | no |
| 257 | Plane.002 | 158 | 32 | 0 | no | 9.590e-08 | no |
| 57 | Plane | 158 | 32 | 0 | no | 9.590e-08 | no |
| 276 | Plane.003 | 158 | 32 | 0 | no | 9.590e-08 | no |
| 262 | Plane.002 | 158 | 32 | 0 | no | 9.590e-08 | no |
| 73 | USsatellite-P1 | 116 | 0 | 0 | yes | 3.927e-07 | no |
| 290 | Cylinder.010 | 94 | 32 | 0 | no | 5.258e-06 | no |
| 271 | Cylinder.008 | 94 | 32 | 0 | no | 5.258e-06 | no |
| 252 | Cylinder.006 | 94 | 32 | 0 | no | 5.258e-06 | no |
| 233 | Cylinder.004 | 94 | 32 | 0 | no | 5.258e-06 | no |
| 251 | Cylinder.006 | 64 | 64 | 0 | no | 1.152e-06 | no |
| 289 | Cylinder.010 | 64 | 64 | 0 | no | 1.152e-06 | no |
| 232 | Cylinder.004 | 64 | 64 | 0 | no | 1.152e-06 | no |
| 270 | Cylinder.008 | 64 | 64 | 0 | no | 1.152e-06 | no |
| 51 | USsatellite-P1 | 58 | 28 | 0 | no | 5.535e-06 | no |
| 52 | USsatellite-P1 | 58 | 28 | 0 | no | 5.535e-06 | no |
| 49 | USsatellite-P1 | 58 | 28 | 0 | no | 5.535e-06 | no |
| 50 | USsatellite-P1 | 58 | 28 | 0 | no | 5.535e-06 | no |
| 83 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 84 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 91 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 92 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 82 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 87 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 80 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 81 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 90 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 88 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 93 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 89 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 95 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 94 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 86 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 85 | USsatellite-P1 | 54 | 8 | 0 | no | 1.370e-07 | no |
| 234 | Plane.001 | 52 | 0 | 0 | yes | 1.917e-05 | no |
| 53 | Plane | 52 | 0 | 0 | yes | 1.917e-05 | no |
| 253 | Plane.002 | 52 | 0 | 0 | yes | 1.917e-05 | no |
| 272 | Plane.003 | 52 | 0 | 0 | yes | 1.917e-05 | no |
| 122 | USsatellite-P1 | 40 | 12 | 0 | no | 8.274e-06 | no |
| 116 | USsatellite-P1 | 40 | 12 | 0 | no | 8.274e-06 | no |
| 142 | USsatellite-P1 | 40 | 12 | 0 | no | 8.274e-06 | no |
| 128 | USsatellite-P1 | 40 | 12 | 0 | no | 8.274e-06 | no |
| 67 | USsatellite-P1 | 38 | 8 | 0 | no | 2.531e-06 | no |
| 69 | USsatellite-P1 | 38 | 8 | 0 | no | 2.531e-06 | no |
| 68 | USsatellite-P1 | 38 | 8 | 0 | no | 2.531e-06 | no |
| 66 | USsatellite-P1 | 38 | 8 | 0 | no | 2.531e-06 | no |
| 113 | USsatellite-P1 | 32 | 0 | 0 | yes | 6.333e-07 | no |
| 108 | USsatellite-P1 | 32 | 0 | 0 | yes | 6.336e-07 | no |
| 107 | USsatellite-P1 | 32 | 0 | 0 | yes | 6.335e-07 | no |
| 106 | USsatellite-P1 | 32 | 0 | 0 | yes | 6.336e-07 | no |
| 112 | USsatellite-P1 | 32 | 0 | 0 | yes | 6.335e-07 | no |
| 111 | USsatellite-P1 | 32 | 0 | 0 | yes | 6.334e-07 | no |
| 110 | USsatellite-P1 | 32 | 0 | 0 | yes | 6.335e-07 | no |
| 109 | USsatellite-P1 | 32 | 0 | 0 | yes | 6.333e-07 | no |
| 72 | USsatellite-P1 | 28 | 0 | 0 | yes | 3.012e-08 | no |
| 74 | USsatellite-P1 | 28 | 0 | 0 | yes | 3.451e-08 | no |
| 71 | USsatellite-P1 | 28 | 0 | 0 | yes | 3.012e-08 | no |
| 77 | USsatellite-P1 | 28 | 0 | 0 | yes | 3.012e-08 | no |
| 76 | USsatellite-P1 | 28 | 0 | 0 | yes | 3.012e-08 | no |
| 75 | USsatellite-P1 | 28 | 0 | 0 | yes | 3.451e-08 | no |
| 78 | USsatellite-P1 | 28 | 0 | 0 | yes | 3.451e-08 | no |
| 79 | USsatellite-P1 | 28 | 0 | 0 | yes | 3.451e-08 | no |
| 100 | USsatellite-P1 | 22 | 8 | 0 | no | 1.101e-07 | no |
| 99 | USsatellite-P1 | 22 | 8 | 0 | no | 1.100e-07 | no |
| 104 | USsatellite-P1 | 22 | 8 | 0 | no | 1.023e-06 | no |
| 97 | USsatellite-P1 | 22 | 8 | 0 | no | 1.100e-07 | no |
| 98 | USsatellite-P1 | 22 | 8 | 0 | no | 1.101e-07 | no |
| 101 | USsatellite-P1 | 22 | 8 | 0 | no | 1.023e-06 | no |
| 103 | USsatellite-P1 | 22 | 8 | 0 | no | 1.023e-06 | no |
| 102 | USsatellite-P1 | 22 | 8 | 0 | no | 1.023e-06 | no |
| 115 | USsatellite-P1 | 16 | 6 | 0 | no | 4.561e-06 | no |
| 114 | USsatellite-P1 | 16 | 6 | 0 | no | 4.561e-06 | no |
| 249 | Cube.003 | 14 | 4 | 0 | no | 1.363e-06 | no |
| 250 | Cube.003 | 14 | 4 | 0 | no | 1.371e-06 | no |
| 287 | Cube.005 | 14 | 4 | 0 | no | 1.363e-06 | no |
| 288 | Cube.005 | 14 | 4 | 0 | no | 1.370e-06 | no |
| 269 | Cube.004 | 14 | 4 | 0 | no | 1.371e-06 | no |
| 268 | Cube.004 | 14 | 4 | 0 | no | 1.363e-06 | no |
| 230 | Cube | 14 | 4 | 0 | no | 1.363e-06 | no |
| 231 | Cube | 14 | 4 | 0 | no | 1.371e-06 | no |

### Largest real openings (loops of non-zero area)

| Edges | Perimeter (m) | Area (m²) | Diameter (m) | Centre x, y, z (m) | Loop closed |
|---|---|---|---|---|---|
| 32 | 0.6890 | 3.765e-02 | 0.2197 | 0.000, 0.397, 0.000 | yes |
| 64 | 0.6869 | 3.699e-02 | 0.2213 | -0.000, 0.279, -0.000 | yes |
| 116 | 0.4364 | 1.411e-02 | 0.1496 | -0.000, 0.337, 0.112 | yes |
| 8 | 0.4135 | 4.665e-03 | 0.1826 | -0.057, -0.105, -0.057 | yes |
| 8 | 0.4135 | 4.665e-03 | 0.1826 | 0.057, -0.105, -0.057 | yes |
| 8 | 0.4135 | 4.665e-03 | 0.1826 | -0.057, -0.105, 0.057 | yes |
| 8 | 0.4135 | 4.665e-03 | 0.1826 | 0.057, -0.105, 0.057 | yes |
| 32 | 0.1989 | 3.139e-03 | 0.0634 | -0.087, -0.028, -0.000 | yes |
| 32 | 0.1989 | 3.139e-03 | 0.0634 | 0.087, -0.028, 0.000 | yes |
| 32 | 0.1989 | 3.139e-03 | 0.0634 | 0.000, -0.028, -0.087 | yes |
| 32 | 0.1989 | 3.139e-03 | 0.0634 | -0.000, -0.028, 0.087 | yes |
| 12 | 0.2500 | 2.867e-03 | 0.0995 | -0.000, -0.016, -0.079 | yes |
| 12 | 0.2500 | 2.867e-03 | 0.0995 | 0.000, -0.016, 0.079 | yes |
| 12 | 0.2500 | 2.867e-03 | 0.0995 | 0.079, -0.016, 0.000 | yes |
| 12 | 0.2500 | 2.867e-03 | 0.0995 | -0.079, -0.016, 0.000 | yes |

Zero-width cracks: 1, total perimeter 0.012 m, longest 0.012 m (T-junctions or unwelded seams; no effect in PO as long as both edges stay joined).

## Symmetries (distance of the transformed surface to the original, Y axis through the centre of the extent in x and z)

Rule `surface`: accepted when 99.9 % of the area lies within 2.07 mm (0.1 x the shortest radar wavelength) and at most 0.5 % of the area lies beyond 1 mm. A symmetry whose image of the az / el grid falls between grid points (rotation 90 deg about the nose) is valid but saves no computation.

| Transform | Area beyond 1 mm | 99.9 % distance (area, mm) | Max distance (mm, information) | Accepted | Used |
|---|---|---|---|---|---|
| mirror x -> -x (YZ plane) | 0.00 % | 0.03 | 0.05 | yes | yes |
| mirror z -> -z (XY plane) | 3.38 % | 36.47 | 46.74 | no | no |
| mirror x <-> z (diagonal plane) | 8.01 % | 84.32 | 90.89 | no | no |
| rotation 180 deg about Y | 3.38 % | 36.47 | 46.74 | no | no |
| rotation 90 deg about Y | 8.01 % | 84.32 | 90.89 | no | no |
| rotation 120 deg about Y | 82.63 % | 202.02 | 206.83 | no | no |
| rotation 45 deg about Y | 85.45 % | 203.19 | 205.93 | no | no |

## Repaired model

`models/US_S0_repaired.obj`: 85982 vertices, 167498 triangles, one `o` block per source object; read back and identical to the repaired mesh (max vertex deviation 0 m).
