# Render engine study -- should the 3D display move to a dedicated engine (Unreal, Unity, Godot or other)?

Study, 13 December 2026 (user: "study the value of moving the rendering to a dedicated graphics engine such as UE,
Unity or other"). Nothing in the code is changed. Values marked **[D]** are proposals for the user to accept or change. Effort
figures are rough person-weeks (pw) for one developer working with Claude, new to the engine concerned; they are
orders of magnitude for choosing a path, not plans.

---

## 1. Summary

- **The display is not today's bottleneck.** Measured on TEST_MOON_KKV_ATTACK (section 2): a truth-only frame costs about
  **4 ms of Python** (`_draw_frame`) **+ 3.5 ms of VTK render**, i.e. about 8 ms, room for 120 fps. With the radar
  running, the Player already shows **40 fps at x100**, and the speed achieved at x100 is **17x, limited by the
  Python radar engine**, not by the display (MP-8, 12 December 2026). A new render engine would not raise x17 to x100.
- **For the engineering tools (Scenario Editor, RMP, Player as a tool), stay on PyQt + VTK.** They are dense Qt
  panels with a 3D view; VTK already solves the hard parts (log depth over planetary scales, OIT translucency,
  constant-screen symbols); a port would cost months and bring nothing measurable.
- **For the game (re-oriented ship, real-time radar picture, truth vs radar view, a product to distribute), a
  dedicated engine is worth it later**, for visual quality, input feel, a game UI and distribution, not for speed.
  The recommended candidate is **Godot 4** (MIT licence, no royalty, light, text scene files that suit an AI-assisted
  git workflow, `Label3D` fixed-size labels, double-precision builds), **fed by the Python simulation over a binary
  IPC "scene feed"**. Unity is the fallback; Unreal only if cinematic visuals become a goal.
- **Staged path:** (G0) cheap VTK fixes now; (G1) define the scene feed, engine-agnostic, valuable even for the VTK
  Player; (G2) a 3-4 pw Godot spike played from a recorded feed with go/no-go criteria; (G3) decision; (G4) the game
  client. Nothing to do before the radar engine itself is fast enough for the game's x100 target.

---

## 2. Where the frame time goes today (measured)

Scratch script (not kept in the repo): Player window (`ui/gui/player_window.PlayerWindow`) on
`scenarios/TEST_MOON_KKV_ATTACK.json`, 1900 x 1050, radar engine not started (truth only: bodies, objects, symbols, labels,
trails, planned paths, range rings and projections, coast lines; no plots, beams nor tracks), main PC, 60 frames at
t = 200-230 s per view, then cProfile on 20 frames.

| View | Actors | `_draw_frame` (Python) median / p90 | VTK render median / p90 | Total |
|---|---|---|---|---|
| Ship | 41 | 4.1 / 4.9 ms | 3.6 / 4.0 ms | ~8 ms |
| Global | 88 | 4.1 / 5.1 ms | 3.5 / 4.1 ms | ~8 ms |

Profile (per frame, ship view, ~5.7 ms under cProfile): `_frame_ship` 4.9 ms, of which screen-space lines
(`_screen_lines` / `_draw_screen`) 1.1 ms, range projection 0.8 ms, coast lines 0.8 ms, bodies 0.8 ms; truth attitude
lookups 0.65 ms (27 calls); `_poly` updates 0.5 ms (16 calls); pyvista attribute indirection (`_vtk_utilities.
__getattribute__`) 0.45-0.8 ms. Global view: `_style_bodies` 0.95 ms, of which 0.55 ms only to rebuild pyvista's
`plotter.actors` dictionary.

`add_point_labels` (pyvista): **2.4 ms per call** (it rebuilds a whole pipeline), consistent with the ~3 ms known.

Figures from the journal with the radar running (MP-7 / MP-8, 12 December 2026, TEST_MOON_KKV_ATTACK ship view): x1 60 fps,
x10 45 fps, x100 40 fps, speed achieved at x100 17x (engine-bound); beams per frame measured median 52 at x1, 613 at
x10, 1 690 at x100, up to 4 765, capped at `tool.loop.beam_max_per_frame` = 300 for the display.

Reading:

1. The GPU work is small (3.5 ms for ~40-90 actors). A game engine's renderer would draw this scene in well under
   1 ms, but that saves about 3 ms out of a frame that is not the limit.
2. Half of the frame is Python building geometry each frame (lines, dashes, projections). An engine does not remove
   that work, it moves it: either into engine-side code (C#, GDScript, C++, shaders), or it stays in Python and is
   shipped over IPC. The win comes from **doing it on the GPU (instancing, shaders) instead of rebuilding VTK
   polydata**, which is possible in VTK too (glyph mappers, shader replacements), only less convenient.
3. Beam drawing is capped at 300 a frame for the display; the uncapped 4 765 would need instanced drawing, which
   every candidate (VTK `vtkGlyph3DMapper` included) offers.
4. The real wall for the game is the radar engine at x100 (17x achieved). That belongs to the RMPv2 / real-time
   pointing work (`Realtime_pointing_model.md`), not to the renderer.

---

## 3. What the 3D display must do (requirements for any engine)

| Need | Today (VTK) | Hard part |
|---|---|---|
| Scales from the Sun at 1 AU, planets and moons (Moon 1 737 km, Jupiter 71 492 km) to the ship (~100 m) and m-scale geometry near the camera | positions in km, near plane at a fraction of the focal distance (`_clip`), every actor writes a **logarithmic depth** (`_log_depth`, relative precision 3e-6 at any distance) | float32 has ~7 digits: 46 m resolution at the Earth-Moon distance, 18 km at 1 AU. Any engine needs camera-relative (floating-origin) rendering plus a depth strategy (reversed-Z or log depth) |
| Textured, lit bodies; atmosphere, halo, rings; wire spheres (CEL OBJS PART) | textures, `_atm` / `_halo` / `_rings` actors, wire grids rebuilt per frame in Python | easy in any engine; better looking in UE / Unity / Godot (PBR, bloom, HDR) |
| Translucent nested volumes (watch sectors, cones, responsibility zones) | depth peeling / OIT (with the known MSAA bypass on translucent lines) | **game engines sort translucent objects per object, without OIT by default**; nested or intersecting volumes need a design choice (edge / Fresnel shading, single-layer, depth prepass, or engine OIT where it exists) |
| Symbols and labels of constant screen size, data blocks, multitrack grouping on screen | `vtkTextActor`, scaled glyphs, screen-space lines computed in Python; labels cost 2.4 ms to create | easy in engines: screen-space UI layer with world-to-screen projection, SDF text, billboards with fixed size; thousands of labels are cheap |
| Plots, tracks, beams (hundreds to thousands per frame), trails, planned paths, coast lines | polydata rebuilt per frame, beams capped at 300 | instancing / GPU line rendering everywhere; data must reach the renderer (IPC) |
| Picking (click a body, a track, a volume), camera modes (global, ship, orbital, follow, centre) | VTK picking, custom camera code | engine physics raycasts or custom picking against symbols; camera code to rewrite in any case |
| Panels: Info table, RADAR STATUS gauges, ~25 view switches, timeline, mission prep forms | PyQt5 widgets beside the view | either keep Qt beside (two windows or embedding) or rebuild in the engine's UI (the earlier game UI proposal `Game_UI_proposal.md` redesigned them; it was rejected by the user and never kept in the repository, the current UI specification is `game_ui/Rationalised_UI_spec.md`) |

---

## 4. Integration architecture with the Python simulation

Whatever the engine, the simulation stays in Python (truth, radar, CMS, numpy; years of validated models). The
Player already runs the radar engine in its own process (`ui/common/radar_process.py`) and sends "what changed" each
turn to the display, which keeps a mirror (`radar_layer._Mirror`). An engine client is the same pattern with a
different consumer:

```
 Python sim process(es)                         render client (VTK Player today, engine X later)
 truth + radar engine + CMS  --- scene feed --->  mirror of the scene, interpolation between turns, drawing, UI
                             <--- commands -----  play / pause / speed / seek / attitude orders / selections
```

### 4.1 Data rates (worst cases from the measurements above)

| Stream | Content per item | Items | Per frame at 60 fps | Rate |
|---|---|---|---|---|
| Object states (truth view) | id, position (3 x f64), velocity (3 x f32), attitude quaternion (4 x f32), flags: ~56 B | 1 000 [D design case] | 56 kB | 3.4 MB/s |
| Radar plots (new) | time, face, range, az, el, SNR, flags: ~40 B | ~200 new | 8 kB | 0.5 MB/s |
| Tracks (CMS view) | id, state (6 x f32), covariance diag, class, identity, threat: ~80 B | 500 | 40 kB | 2.4 MB/s |
| Beams started | time, face, band, az, el, width, range: ~32 B | 4 765 (uncapped x100 peak) | 152 kB | 9 MB/s |
| Status (gauges, rates, drift) | a few hundred numbers | 4 to 10 per second | -- | < 0.1 MB/s |
| **Total** | | | **~260 kB** | **~16 MB/s** |

16 MB/s is trivial for shared memory (GB/s) and easy for a local TCP or named-pipe socket (several hundred MB/s on
loopback). It is **not** trivial for JSON (encoding 5 000 beams in Python costs milliseconds): the feed must be
**binary** (numpy structured arrays written as raw bytes, or FlatBuffers / Cap'n Proto with a schema shared by both
sides).

### 4.2 Transport options

| Transport | Latency | Ease Python side | Ease engine side | Remark |
|---|---|---|---|---|
| Shared memory ring buffer (`multiprocessing.shared_memory`, Windows file mapping) + a small socket for commands | < 1 ms | easy (numpy views) | Unity / C# `MemoryMappedFile` easy; Godot needs a small GDExtension or C# ; UE C++ easy | fastest; one machine only |
| Local TCP / named pipe, length-prefixed binary messages | 1-2 ms | easy (`socket`, `asyncio`) | built in everywhere (Godot `StreamPeerTCP`, C# sockets, UE `FSocket`) | **recommended to start**: simple, debuggable, record/replay is a file of the same messages, can cross machines |
| WebSocket binary | 1-3 ms | `websockets` | three.js natively; Godot `WebSocketPeer`; Unity / UE via libraries | the natural choice for a browser front-end |
| gRPC / ZeroMQ | 1-2 ms | easy | libraries in every engine | adds a dependency for little gain here |

Record and replay: if the feed is a stream of messages, a recorded file replays a run in the client without Python.
This is what makes an engine spike cheap (section 7).

---

## 5. Candidates compared

### 5.1 Unreal Engine 5

- **Rendering:** the best of the list (Lumen, Nanite, PBR, volumetrics, post-processing). Far beyond what a radar
  picture needs; heavy (editor and project tens of GB, shader compiles).
- **Scale:** **Large World Coordinates** (UE 5.0+): double-precision transforms on the CPU, camera-relative rendering
  on the GPU; world bounds up to about 88 million km once the UE4 limit is removed (Epic documentation). Enough for
  the Earth-Moon system, not for 1 AU in one frame (Sun as a sky object or a separate scaled layer, as many space
  games do).
- **Translucency:** per-object sorting; an experimental OIT mode exists (sorted pixels, since 5.1); nested volumes
  still need care.
- **Text / symbols:** UMG / Slate screen-space widgets, widget components, Niagara for many instances; fine.
- **Python interop:** Python in UE is **editor-only** (not in packaged games, Epic documentation); Remote Control API is
  disabled in packaged builds. The feed client must be a C++ plugin (socket or shared memory). Community runtime
  Python plugins exist but are unofficial.
- **UI:** rebuild in UMG; Qt beside is not practical.
- **Skills / workflow:** C++ and Blueprints. **Blueprints are binary `.uasset` files**: not diffable, not editable by
  Claude, poor fit for this project's text-and-git, AI-assisted way of working. C++ only is possible but slow to
  iterate (compile times).
- **Build / distribution:** large packages (hundreds of MB to GB); Windows first-class.
- **Licence:** free; **5 % royalty on lifetime gross revenue above USD 1 M per product**; sales through the Epic Games
  Store are royalty-free; 3.5 % under "Launch Everywhere with Epic".
- **Effort:** spike 5-6 pw; parity client (Player views, feed, picking, overlays) 20-35 pw; game UI on top.
- **Risk:** high (learning curve, binary assets, size), for visuals the game does not need.

### 5.2 Unity 6

- **Rendering:** very good (URP for speed, HDRP for quality); huge asset ecosystem.
- **Scale:** transforms are **float32**; large worlds need a **floating origin** (shift the world so the camera stays
  near 0) and usually scaled layers for planets / Sun. Well-known pattern, but code to own. Doubles are fine in C#
  for the logic.
- **Translucency:** per-object sorting; no built-in OIT in URP (assets or custom passes).
- **Text / symbols:** TextMeshPro (SDF), UI Toolkit / uGUI screen-space; fine for thousands of labels.
- **Python interop:** none needed; C# sockets and `MemoryMappedFile` are standard. (Python for Unity is editor-only.)
- **UI:** rebuild in UI Toolkit (CSS-like) or uGUI.
- **Skills / workflow:** C#, which Claude writes well; scenes and prefabs are YAML (text, mergeable with effort).
- **Build / distribution:** good, 100-300 MB packages, IL2CPP.
- **Licence:** Runtime Fee cancelled (September 2024). Unity Personal free up to USD 200 k revenue or funding per
  year; above, **Unity Pro about USD 2 310 per seat per year** (2026 price, +5 % in January 2026); Enterprise above USD
  25 M. No royalty. The 2023 Runtime Fee episode is a **governance risk** (terms changed unilaterally once).
- **Effort:** spike 3-4 pw; parity client 14-24 pw.
- **Risk:** medium (licence terms, floating origin to write).

### 5.3 Godot 4 (recommended for the game client)

- **Rendering:** good (Forward+ Vulkan / D3D12 renderer, PBR, glow, volumetric fog); below UE / Unity at the top
  end, more than enough for a stylised tactical picture with textured bodies.
- **Scale:** **double-precision builds** (`precision=double`, "large world coordinates"): doubles in transforms and
  physics, camera-relative rendering; requires compiling the editor and export templates (documented, scripted), a
  small performance cost; shader-side positions stay float (custom world-space shaders do not gain). Plus a floating
  origin or scaled layer for the Sun / distant planets, as everywhere.
- **Translucency:** per-object sorting, no OIT; same design choice for nested volumes as UE / Unity.
- **Text / symbols:** `Label3D` with **`fixed_size`** (constant screen size, billboard), MSDF fonts; `Control` UI for
  screen overlays; `MultiMeshInstance3D` for thousands of instances (symbols, beams).
- **Python interop:** Python in Godot is immature (py4godot under active development, alpha for 4.7; godot-python not
  ported to Godot 4). Keep the sim out of process; client in GDScript (built in) or C#; `StreamPeerTCP` /
  `PacketPeerUDP` / `WebSocketPeer` built in; GDExtension (C++ / Rust) if shared memory is wanted.
- **UI:** rebuild in Godot `Control` nodes (themeable; the game UI proposal fits); Qt beside possible for tools.
- **Skills / workflow:** GDScript is Python-like; **scenes (`.tscn`) and resources (`.tres`) are plain text**: diffable,
  editable by Claude, fit the project's git workflow. Small editor (~100 MB), fast to open, no shader compile waits.
- **Build / distribution:** small exports (~50-100 MB plus assets); Windows, Linux, macOS.
- **Licence:** **MIT, no fee, no royalty, no seat cost**; the engine can be forked if ever needed.
- **Effort:** spike 3-4 pw; parity client 14-22 pw; game UI 8-16 pw more.
- **Risk:** medium-low (double build to maintain, smaller ecosystem, translucency design).

### 5.4 Lighter alternatives keeping Python

| Option | Rendering | Scale | Translucency | Text / overlays | Qt integration | Effort to replace `sim_view.py` (6 150 lines) | Licence | Verdict |
|---|---|---|---|---|---|---|---|---|
| **pygfx / wgpu-py** (WebGPU: Vulkan / D3D12 / Metal) | modern, three.js-like scene graph | float32 GPU; camera-relative to write | **OIT built in** (weighted blended and others) | **SDF text built in** | renders in a Qt widget (`rendercanvas`) | 8-14 pw | BSD-2 | the best Python option if VTK is ever outgrown; still 0.x, API changes |
| **VisPy** | older gloo backend; its future is pygfx-based | float32 | basic | basic | Qt widget | 10-16 pw | BSD | superseded by pygfx |
| **Panda3D** | a real game engine, Python-first, C++ core | float32 by default, double build possible | sorting, no OIT | TextNode, billboards, DirectGUI | awkward (own window) | 10-16 pw | BSD | capable but 1.11 long delayed (1.10.x releases only); small community |
| **ModernGL** | whatever you write | whatever you write | whatever you write | to write | Qt widget | 16-26 pw (an engine to build) | MIT | too low level for the gain |
| **Qt Quick 3D** (via PySide6 / QML) | good PBR, integrates with Qt UI | float32, no large-world support | per-object sorting | QML overlays, excellent | native | 12-20 pw, plus QML for the UI | **GPL v3 or commercial** (not LGPL) | attractive for one-toolkit UI, weak on scale |
| **three.js / WebGL-WebGPU front-end** | very good, huge ecosystem | float32; **`logarithmicDepthBuffer` built in**; camera-relative to write | sorting; OIT via examples | `CSS2DRenderer` / troika SDF text, HTML overlays | `QWebEngineView` or Electron / browser | 12-20 pw (JavaScript / TypeScript) | MIT | good for a web or remote client; a second language and runtime |

### 5.5 Stay on VTK, with targeted optimisations

What VTK (BSD-3) and pyvista (MIT) already give: log depth and near-plane control, depth peeling / OIT, textured
bodies, Qt embedding, picking, offscreen capture, a mature and stable API. What costs today and can be fixed:

| Fix | Measured cost now | Expected | Effort |
|---|---|---|---|
| Label pool: reuse `vtkTextActor` / `vtkBillboardTextActor3D` objects instead of `add_point_labels` (2.4 ms each); already done in places (`view3d` live labels) | 2.4 ms per new label | ~0.05 ms per update | 0.5-1 pw |
| Bypass pyvista on per-frame paths (`_poly`, `plotter.actors` rebuilt in `_style_bodies`): hold the raw VTK objects | 0.5-1.5 ms per frame | -1 ms | 0.5 pw |
| Instanced beams / plots / symbols (`vtkGlyph3DMapper`, one actor per kind, arrays updated in place): lifts the 300-beam cap | beams capped at 300 | 5 000 beams in ~1-2 ms | 1-2 pw |
| Screen-space lines and dashes in a shader (vertex shader replacement) instead of numpy each frame | ~1.1 ms | ~0.2 ms | 1-2 pw |
| Wire spheres as fixed meshes with a model matrix instead of rebuilt grids | part of `_style_bodies` | -0.3 ms | 0.3 pw |

Total about 3-5 pw for a frame of ~4-5 ms with uncapped beams. Limits that remain: VTK is not a game engine (no
input system, audio, animation, game UI, packaging story), its rendering looks "scientific", and distributing a
PyQt + VTK + numpy application is a 300-600 MB PyInstaller bundle.

### 5.6 Licences that matter for a commercial game, whatever the 3D choice

- **PyQt5 is GPL v3 or commercial (Riverbank).** A closed-source commercial game shipping PyQt5 needs the commercial
  PyQt licence, or a move to **PySide6 (LGPL v3)**, which is nearly API-compatible. Qt Quick 3D and some Qt add-ons
  are GPL / commercial only.
- VTK BSD-3, pyvista MIT, numpy BSD, Godot MIT: no constraint.
- Unity: seats above USD 200 k. Unreal: 5 % above USD 1 M gross per product (Epic store sales exempt).

---

## 6. Synthesis

| Criterion | VTK (optimised) | pygfx | Godot 4 | Unity 6 | Unreal 5 | three.js |
|---|---|---|---|---|---|---|
| Visual quality for a game | low-medium | medium | good | very good | best | good |
| Planet-to-metre scale | done (log depth) | to write | double build + layers | floating origin to write | LWC built in | log depth built in, origin to write |
| Nested translucent volumes | OIT done | OIT built in | design choice | design choice | experimental OIT | design choice |
| Constant-size labels, thousands | costly, fixable | SDF built in | `Label3D` fixed size | TextMeshPro | UMG / widgets | CSS2D / SDF |
| Python sim integration | in process / mirror (now) | in process | IPC (TCP built in) | IPC (C#) | IPC (C++ plugin) | WebSocket |
| Keeps the Qt panels | yes | yes | no (rebuild) | no (rebuild) | no (rebuild) | partly (web view) |
| AI-assisted text workflow | yes | yes | **yes (text scenes)** | partly (YAML) | **poor (binary assets)** | yes |
| Licence cost | none (PyQt: see 5.6) | none | **none** | seats > USD 200 k | 5 % > USD 1 M | none |
| Effort to a parity 3D client | 3-5 pw (fixes) | 8-14 pw | 14-22 pw | 14-24 pw | 20-35 pw | 12-20 pw |
| Effort to a full game UI on top | n/a | n/a | +8-16 pw | +8-16 pw | +10-20 pw | +8-16 pw |
| Main risk | looks, packaging | 0.x API churn | double build, ecosystem | licence governance | learning curve, size | second language / runtime |

---

## 7. Recommendation and staged path

**Do not switch the tools.** Keep PyQt + VTK for the Scenario Editor, the mission preparation (`scene_view.py`) and
the Player as an engineering tool. **Plan a separate game client in Godot 4, fed by the Python simulation over a
binary scene feed**, and decide on it with a short spike, after the radar engine can hold the game's speed.

| Stage | Content | Effort | Gate to the next |
|---|---|---|---|
| **G0** (any time, optional) | VTK quick fixes of 5.5: label pool, pyvista bypass on per-frame paths, instanced beams (cap lifted) | 2-4 pw | none; only if the Player feels slow or the beam cap bothers |
| **G1** | **Scene feed v1**: a versioned binary message schema (object states, plots, tracks, beams, status, events; commands back), written by `radar_process.py` / the truth player; a recorder to a file; the VTK Player consumes it through its existing mirror (no visible change) | 2-3 pw | schema reviewed by the user; feed rate measured on TEST_MOON_KKV_ATTACK at x100 |
| **G2** | **Godot spike** (separate folder, not in `app/`): Moon textured + ship model + celestial bodies; objects as `MultiMesh` symbols with `Label3D` fixed-size labels; beams instanced; one nested pair of translucent volumes; ship / global camera; played from a **recorded feed** of TEST_MOON_KKV_ATTACK, then live over TCP | 3-4 pw | criteria below |
| **G3** | Decision: go Godot / try Unity instead / stay VTK + pygfx later | -- | user |
| **G4** | Game client: views of the Player, truth vs radar toggle, picking, attitude orders back to the sim, game UI of `game_ui/Rationalised_UI_spec.md` in Godot `Control`s | 20-35 pw | per the game roadmap |

**Spike criteria (G2) [D]:**

| Criterion | Proposed threshold [D] |
|---|---|
| Frame rate at 1920 x 1080 on the main PC, 1 000 objects with labels + 5 000 beams + volumes | >= 60 fps, p99 frame <= 25 ms |
| Depth precision | no z-fighting nor jitter from 1 m near the ship to 400 000 km (Moon / Earth), Sun drawn |
| Translucent nested volumes | readable without popping when the camera turns (a chosen shading style, user check on screen) |
| Labels | constant screen size, no flicker, 1 000 on screen at once |
| Sim-to-screen latency (live feed) | <= 50 ms |
| Feed | <= 20 MB/s at x100, client CPU <= 1 core |
| Dev workflow | every scene / script change is a text diff in git |

**A small first step** (inside G1, about 2-3 days): write the scene feed schema as one Python module with numpy
structured dtypes plus a recorder hooked on the Player's mirror, and record 60 s of TEST_MOON_KKV_ATTACK at x10 and x100; measure
message sizes and encode time. This is useful for the VTK Player too (replay without the engine) and is the only
input a Godot spike needs.

---

## 8. Decisions for the user [D]

| # | Decision | Proposal [D] |
|---|---|---|
| D1 | Switch the tools (SE, RMP, Player) to another renderer? | **No**: stay PyQt + VTK; optional G0 fixes only |
| D2 | A dedicated game client in an engine, in time? | **Yes, later**: after the radar engine holds the game's speed (x100), not before |
| D3 | Engine for the game client | **Godot 4** (double-precision build); fallback Unity 6; Unreal only if cinematic visuals become a goal |
| D4 | Client language | **GDScript** first (Python-like), C# where performance asks |
| D5 | Sim-client link | **Local TCP, length-prefixed binary messages** (numpy dtypes / FlatBuffers); shared memory only if measured necessary; same messages recorded to file for replay |
| D6 | Feed design case | 1 000 objects, 500 tracks, 5 000 beams per frame, 60 fps (~16 MB/s) |
| D7 | Game UI | rebuilt in the engine (from `game_ui/Rationalised_UI_spec.md`; the earlier `Game_UI_proposal.md` was rejected); Qt kept for the tools only |
| D8 | Nested translucent volumes in the engine | edge / Fresnel shading with light fill, no OIT dependency |
| D9 | Very distant bodies (Sun, outer planets) | drawn in a scaled background layer (sky-like), the near scene in doubles camera-relative |
| D10 | PyQt licence for a commercial release | move the tools to **PySide6 (LGPL)** before any commercial distribution, or buy the PyQt commercial licence |
| D11 | Spike budget and criteria | 3-4 pw, criteria of section 7 |
| D12 | When to start G1 (scene feed) | after the current CMS / tracking work; it does not block anything |

---

## 9. Sources (checked 13 December 2026)

- Unreal Engine licence and royalty: <https://www.unrealengine.com/license>, Large World Coordinates:
  <https://dev.epicgames.com/documentation/unreal-engine/large-world-coordinates-in-unreal-engine-5>, Python editor-only:
  <https://dev.epicgames.com/documentation/unreal-engine/scripting-the-unreal-editor-using-python>, Remote Control:
  <https://dev.epicgames.com/documentation/unreal-engine/remote-control-for-unreal-engine>
- Unity Runtime Fee cancellation: <https://unity.com/blog/unity-is-canceling-the-runtime-fee>; pricing changes:
  <https://unity.com/products/pricing-updates>
- Godot large world coordinates: <https://docs.godotengine.org/en/stable/tutorials/physics/large_world_coordinates.html>;
  double precision on the GPU: <https://godotengine.org/article/emulating-double-precision-gpu-render-large-worlds>;
  py4godot: <https://store.godotengine.org/asset/niklas-zimmer/py4godot/>; godot-python status:
  <https://github.com/touilleMan/godot-python/discussions/400>
- pygfx: <https://github.com/pygfx/pygfx>; wgpu-py: <https://github.com/pygfx/wgpu-py>
- Panda3D releases: <https://www.panda3d.org/blog/>
- Project measurements: scratch run of this study (section 2); `Decision_journal.md` (Player display speed, 12
  December 2026); `MVP_progress.toml` R5m-e, MP-7, MP-8; `radar_system.toml` `tool.loop.beam_max_per_frame`.
