# Textures and models of the celestial bodies

State on 30 October 2026 (decisions P48 and P49 of the decision journal `Decision_journal.md`). The maps are in
`assets/textures/<English name in lower case>.jpg` and the shape models in `assets/models/<Name>.obj`.

## Expected formats

- **Map**: equirectangular 2:1, north up. The longitude convention of each map is noted in `MAP_LON`
  (`ui/common/sim_view.py`): by default longitude 0 at the centre and east to the right; otherwise east longitude from 0 to
  360° from the left edge. Every map is read in RGB and reduced to 8 192 px wide at most.
- **Model**: OBJ in km, or of unit size brought back to the mean radius. Its axes are taken as those of the frame of
  the body (X the long axis, turned toward the planet; Z the pole), which is set model by model in `SHAPE_MODELS`. The
  mapping of the texture is recomputed from the shape; the texture coordinates of the file are not used.
- A body without a map is drawn in a plain colour. A body without a model is drawn as a sphere of its mean radius.

## State per body

| Body | Map | Model | Orientation of the map |
|---|---|---|---|
| Sun, Earth, Moon | yes | sphere | — |
| Mercury, Venus, Mars, Jupiter, Saturn (and rings), Uranus, Neptune, Pluto | yes | sphere | assumed (0 at the centre) |
| Phobos | yes | yes | checked (Stickney and Limtoc seen from 49° W) |
| Deimos | yes | yes | default, consistent rendering, no landmark checked |
| Io | yes | sphere | checked (Pele, Loki) |
| Europa | yes | sphere | checked (Pwyll, trailing hemisphere) |
| Ganymede | yes | sphere | checked (Galileo Regio, Osiris) |
| Callisto | yes | sphere | checked (Valhalla) |
| Amalthea | yes (low resolution) | yes (Stooke) | default, plausible (large depression on that of the model) |
| Thebe | — (no data) | yes (Stooke) | — |
| Metis | — (no data) | — (no data) | — |
| Himalia | — | — | — |
| Mimas | yes | sphere | checked (Herschel) |
| Enceladus | yes | sphere | assumed like the other moons of Saturn |
| Tethys | yes | sphere | checked (Odysseus) |
| Dione | yes | sphere | deduced (wisps of the trailing hemisphere) |
| Rhea | yes | sphere | deduced (wisps); Inktomi unclear, to confirm |
| Titan | yes | sphere | checked (Xanadu) |
| Hyperion | yes (low resolution) | yes (Thomas) | default, checked (large crater on the basin of the model); chaotic rotation, axes by convention |
| Iapetus | yes | yes (Schenk relief) | map checked (Cassini Regio); longitude 0 of the relief not checked |
| Phoebe, Janus, Epimetheus, Prometheus, Pandora, Helene, Atlas | — | — | — |
| Miranda, Ariel, Umbriel, Titania, Oberon | yes | sphere | not checked (only the southern hemisphere was photographed) |
| Triton | yes | sphere | not checked (same reason) |
| Larissa | — (no data) | yes (Stooke) | — |
| Proteus, Galatea, Despina, Thalassa, Naiad | — | — | — |
| Nereid | — | — | never resolved: grey sphere |
| Charon | yes | sphere | not checked |
| Nix, Hydra | — | — | — |

## Gaps

1. **Missing maps** for models already supplied: Thebe, Larissa (no data available according to the user,
   30 October 2026: they stay in a plain colour).
2. **Missing models and maps**: Himalia, Phoebe, Janus, Epimetheus, Prometheus, Pandora, Helene, Atlas, Proteus,
   Galatea, Despina, Thalassa, Naiad, Nix, Hydra. Metis: no data available according to the user.
3. **Orientations to confirm**: Miranda, Ariel, Umbriel, Titania, Oberon, Triton, Charon (no reliable landmark), Rhea,
   Deimos, Amalthea, longitude 0 of the relief of Iapetus, maps of the planets.
4. **Credits to complete** in the About window: the line of the textures, which still cites only those of the Earth,
   the Moon and the Sun (the models of Phobos and Deimos: NASA/JPL-Caltech, added on 30 October 2026).
5. **Data from memory, to check**: physical data and rotation of the planets (`[sim.planets]`), Info sheets of the
   planets, radii of the rings of Saturn (`tool.display.sim_saturn_rings_km`), colours of the points.
6. **Ephemerides of the moons**: mean elements of the JPL; shape and orientation of the orbits are right but the phase
   drifts over the years (Laplace resonance of Io, Europa and Ganymede: 180° in 2000, 190° in 2050). Precise scenarios
   around a moon will need real ephemerides (SPICE files of the JPL).
7. **Central bodies other than the Earth and the Moon** (P50): J2 of the Sun, of Pluto and of the moons left at 0 (no
   source read gives it; Io, Europa, Ganymede, Callisto and Titan have a notable one); no radar noise nor clutter for
   these bodies, which only occult, and they therefore do not appear in the sky of an exported mission.
