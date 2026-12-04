# FR: closed surface for the method of moments (way B, point 4)

S0 mesh 161852 vertices, 319594 triangles (67 open, interpenetrating parts: `FR_mom_mesh.md`). Alpha wrap (pymeshlab / CGAL) of the whole assembly, alpha 3 mm, offset 0.3 mm (user 5 Dec 2026); isotropic remeshing, 10 iterations, sharp edges above 30 deg kept. Frequency 2 GHz, lambda 149.9 mm. Meshes in `out/FR/mom/` (not in git).

## Wrap

- 163493 vertices, 326982 triangles, 95 s.
- Topology: is_mesh_two_manifold True, boundary_edges 0, connected_components_number 1, genus 0, non_two_manifold_edges 0, non_two_manifold_vertices 0; self-intersecting triangles 22.
- Hausdorff wrap -> S0 (how far the wrap is from the original surface): mean 0.37 mm, RMS 0.43 mm, max 3.03 mm.
- Hausdorff S0 -> wrap (buried / inner surfaces give large values, expected): mean 0.90 mm, RMS 2.48 mm, max 34.87 mm.

## Remeshes

| Mesh | h (mm) | Triangles | Unknowns (RWG) | Dense matrix (GB) | Edge length median / 5 % / 95 % / max (mm) | Min angle (deg) / share < 20 deg | Boundary / non-manifold edges | Self-intersecting | Components / genus | To wrap mean / max (mm) |
|---|---|---|---|---|---|---|---|---|---|---|
| lambda / 10 | 15.0 | 44536 | 66804 | 71.4 | 7.7 / 2.6 / 17.4 / 28.1 | 0.1 / 13.7 % | 0 / 0 | 27 | 1 / 0 | 0.26 / 8.39 |
| lambda / 8 | 18.7 | 39402 | 59103 | 55.9 | 6.5 / 2.5 / 21.1 / 33.1 | 0.6 / 16.8 % | 0 / 0 | 23 | 1 / 0 | 0.35 / 10.94 |

Total 115 s.
