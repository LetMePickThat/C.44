# Rationalised UI: specification of the windows' chrome

Status: prototype, 13 December 2026 (branch of the agent's worktree, not merged). Scope: the chrome of the three tools:
menus, header lines, buttons, switches, value boxes, panels, tabs, status bars, dialogs, fonts and their colours.
**Out of scope and unchanged**: the 3D views' own colours (bodies, tracks, identity colours, plots, beams, volumes,
background, view frames), every computation, model, parameter value and behaviour of the radar and the simulation.

The three tools:

| Tool | Entry | Window | Main content |
|---|---|---|---|
| Scenario Editor | `scenario_tool.py` | `ui/gui/scenario_window.py` | `ui/suite/scenario_tab.py`, `sim_view.py` |
| Radar Mission Preparation (RMP) | `main.py` | `ui/suite/main_window.py` | `prep_tab.py`, `profile_tab.py`, `results_tab.py`, `scene_view.py` |
| Radar Mission Player | `radar_player.py` | `ui/gui/player_window.py` | `sim_view.py`, `radar_layer.py` |

This document is not the earlier proposal (`Game_UI_proposal.md`, rejected by the user as "too LLM in its design"):
no new window structure, no modes, no invented panel names, no decoration. It keeps the three windows as they are and
gives them one set of rules, taken from what the reference displays actually do.

---

## 1. What the reference displays do

Images in `Documentation/game_ui/Reference images/`. Only what can be seen in them is written here.

### 1.1 Palette: dark neutral, colour reserved for meaning

- **Orion** (`Capture d'écran 2026-12-13 123811.png`, `...123827.png`, `...123849.png`, `...123855.png`,
  `...123907.png`, `maxresdefault.jpg`): black background; text white or light grey; values green when live
  (`1250`, `-1556`, `0.03` in boxed fields); **grey** for values not applicable (`0/2`, `0/3` in the abort triggers);
  **green** for soft keys and the active title bar (`Flight.Abort`, `GNC.Switch`); **yellow / amber** for a caution
  value (`789↑ W`, `143.0↑ V`) and **red** for an out-of-limit value (`176.0↑ V`, `1035↑ W`); **magenta** only for the
  one selected procedure step and its pop-up (`He X-feed Valve`). Everything else is white lines on black.
- **F-35** (`1716842622281.jpg`, `glass-cockpit.jpg`, `sshot_180310_045311.jpg`): black or very dark grey; green
  and cyan legends; a legend inside a **box** when it is the selected option (`FCR`, `HSD`, `TWS`); red for threats;
  yellow-black hatching only for a warning frame (`DUMP`, the engine gauge).
- **A400M** (`u1np0ee6bjwz.jpg`): the whole cockpit lit in one green on black; displays mostly black with a few
  colours; no chrome colour beyond the lit legends.
- **Virginia-class** (`US_Navy_..._Virginia's_(SSN_774)...jpg`): black; values large and green; **red** for the
  failed / zero pressure values (`0 psig`, `0.3`); amber outlines for one family of components, blue for another
  (pipes by fluid: a meaning, not decoration); status line at the bottom in boxes (`DG Normal`, `Shutdown initiated
  by: ...`).
- **IRIS terminal** (`66a7ba42..._EchoGuardCapture-p-1080.jpeg`): dark neutral grey chrome (`#2b2b2b`-like), white
  text, a single **orange** frame for the focused view, red for the non-cooperative track and its alert count,
  green only for coverage on the map. The tool bar is flat grey buttons with icons; the selected tool slightly lighter.
- **ATC SimCWP** (`1108122965.jpg`): dark navy background; flat dark grey buttons at the top in **two rows of equal
  size**; the selected button lighter (`DSC`, `SPV`, `HST`); tables with small grey column headers in capitals;
  colour reserved for the conflict list values (red / green identifiers).
- **Submarine TMA, Modern Naval Warfare** (`ModNavalWar-camp-scen-tma1_s1.webp`, `...right_of_conn.webp`): black
  display; labels in **capitals** (`BRG`, `RNG`, `CRS`, `SPD`); fixed values grey, **editable values amber in boxed
  fields with steppers**; a row of equal-width flat grey buttons in capitals at the bottom right (`APPLY`, `RESET`,
  `DELETE`, `SNAPSHOT`, `MERGE`, `SPLIT`); the console bezel with physical keys at a fixed edge.

### 1.2 Layout and controls

- **Commands at fixed edges.** Orion, F-35 and the A400M's MFDs put the soft keys round the display's edges (Orion
  `maxresdefault.jpg`: keys on all four sides, their legends on the screen's border; Orion abort page: `Auto Abort`,
  `MECO Target`, `Abort Oride` stacked on the right edge; F-35: the portal names `TWS CMDS ACS FLCS LIGHTS SFD` along
  the bottom). A command never wanders: the same key is always in the same place.
- **One button shape.** Every soft key of a display has the same size and the same look; state is shown by fill or
  outline, never by a new shape (Orion `GNC.Switch`: `Norm` boxes, the focused one outlined bright green; F-35:
  selected legend boxed).
- **Boxed values.** Values that matter, and every editable value, are in a rectangular box (Orion `Vi 0.03`,
  `H 1250`; TMA `162 deg`, `9,798.3 yds`; the power page's `Pwr A 128.0 V 600 W` boxes).
- **Legends in capitals, small**, over or beside what they name (TMA `BRG RNG CRS SPD`, CWP column heads, F-35
  `FUEL`, `TFLIR`); Orion keeps mixed case for its text but its legends are short and plain (`Roll Pitch Yaw`).
- **Monospace or DIN-like sans** (Orion: a DejaVu Sans Mono-like face for everything; F-35: a narrow sans; TMA: a
  condensed sans for legends, monospace digits).
- **Title / status lines** in a band at the top (Orion: `Flight.PFD | G 034/22:15:23 | Flight.Abort`; IRIS: clock,
  alarms, terminal name) and a status band at the bottom (Virginia).
- **No decoration**: no gradients, no glow, no rounded "bubbles", no shadows; lines are 1 px, frames thin, panels
  are separated by a line or a background step, not by ornaments.

### 1.3 What we take

1. A dark neutral chrome (near-black / dark grey steps), light grey text, a dimmer grey for legends.
2. Green = selected / engaged / on, and the main action (Orion soft keys, F-35 boxed legend, A400M).
3. Cyan = where the keyboard is (focus) (F-35 cyan legends of the selectable items).
4. Amber = caution, red = warning; never for decoration.
5. One button shape, one value-box shape, square corners, 1 px lines.
6. Legends (panel titles, section titles) in small capitals.
7. A DIN-like sans for the text (Bahnschrift, Windows' DIN 1451), monospace for the values typed in boxes (Consolas).
8. The same commands in the same places in the three tools: one menu bar, the same order, the same names, the same
   shortcuts; the document's name at the same place; the main action in the same colour.

---

## 2. Audit of the three tools (13 December 2026, before)

Screenshots: `Documentation/game_ui/rationalised/before_*.png` (made by `make_screenshots.py before`, on
`scenarios/KKV test.json`; the fast estimate paused, so the RMP shows `ESTIMATE PAUSED - PLAN RUNNING`; the Player's
radar not started: its controls are shown on the work file's mission only, as starting the radar rebuilds its plan,
a long computation not allowed while another test run uses the machine).

### 2.1 Menus

| | Scenario Editor | RMP | Player |
|---|---|---|---|
| Top level | a `File` button in a header line (no menu bar) | a `File` button in the header line, then the mode tabs | a `File` button in the header line, then the file's name |
| File items | New... / Open... / Save / Save as... / Scenario properties... / Export mission at t... / Record run... / Open run... / About... | New / Open... / Save / Save as... / Mission Settings... / Radar configuration > / Export > / Parameters... / About... | Open mission... / About... |
| Shortcuts | Ctrl+N, O, S, Shift+S (QShortcut; not shown in the menu) | same | Ctrl+O only |
| About | in File | in File | in File |
| Parameters (radar_system.toml) | none | in File | none |
| Exit | none (window's X) | none | none |
| Alt / keyboard access to the menu | no (a tool button) | no | no |

### 2.2 Header, primary action, status bar

| | Scenario Editor | RMP | Player |
|---|---|---|---|
| Header line | File only | File + mode tabs (blue selected tab) | File + file name |
| Main action | none (Propagate hidden, in the status bar) | `Calculate` (blue `#2b579a`, drop-down) at the left end of the playback row | none |
| File name | status bar, left | status bar, left | header line, beside File |
| Status bar | file, validation (`darkgreen` / `darkred` bold), preview state, progress bar | file | `No propagation yet` (a Scenario Editor state that does not apply), empty progress bar |

### 2.3 Controls

| Control | Where | Look |
|---|---|---|
| Switch (`controls.Toggle`) | 3D view options of the three tools | blue `#2f7de1` track when on; in the Scenario Editor and the Player the track takes the **current view's colour** (blue global, green ship, orange orbital: user, 30 October 2026); grey `#8a8f99` off |
| Check box (`QCheckBox`) | RMP forms (Ku burn-through, saturation limit, limb watch, popup, self-protection), the sector list (visibility), results' report annex | native Windows check box |
| Push buttons | `+ attitude`, `+ burn`, `Remove` (red filled `#c62828`), `Show all` / `Hide all`, `Recenter view`, `Use this instant`, `Recompute` / `Cancel`, `Undo the edits / Save / Close` | native; one red filled exception |
| Add buttons | `+` as a 15 pt glyph (menu button) for elements and sectors | text only, no frame |
| Tool buttons | `Calculate` (blue filled, menu), view buttons (pale fill in the view's colour, full when chosen) | three styles |
| Playback | `|<`, play icon, `>|` (40 px), speed combo, slider with event marks (amber `#e8a33d`) | native |
| Value boxes | `DecimalSpinBox`, `QSpinBox`, `QLineEdit`; manoeuvre vectors tinted with their axis colour over **white** | native white; invalid JSON pink `#ffd6d6` |
| Tables / trees | elements tree, actions, Info table, sector list, mission plans, alerts, results tables | native white |
| Group boxes | `Elements`, `Info`, `3D view`, `Actions`, `Watch sectors`, `Mission plans`, `Alerts`, results' groups | native; titles mixed case |
| Section titles in the view's options | `Objects (truth layer):`, `Ship:`, `Environment:`, `UI:`; RMP `Display:`, `Scenario objects:`, `Orbits (global view):` | bold, mixed case, colon |
| Mode tabs (RMP) | Mission preparation / Profile / Results (closable) | own sheet, blue selected |

### 2.4 Colours of the chrome (inline styles, `ui/`)

No application palette, no application stylesheet, no application font: the native Windows style, Segoe UI 9 pt,
and about 40 inline `setStyleSheet` calls. Colours found in the chrome:

- blues: `#2b579a` (Calculate, mode tabs, PRIMARY_STYLE, recalibrated badge), `#2f7de1` (switch on), `#4a78b5`;
- reds: `#d6453d`, `#c62828`, `#c0392b`, `#a8432f`, `#d84343`, `darkred`, `#ff2d2d` (six reds for one meaning);
- ambers: `#e08a1e`, `#b7791f`, `#e8a33d`, `#ff8c00`, `#d08a3a` (five ambers);
- greens: `#2fa35a`, `#2f8a4f`, `#4caf50`, `darkgreen` (four greens);
- greys for muted text: `#8a8f99`, `#8a8f98`, `#6b7280`, `#606060`, `#a0a0a0`, `gray`, `#9aa0aa`;
- custom painted charts (profile, timeline) on their own white "paper".

### 2.5 Inconsistencies

| # | Inconsistency | Between / within | Fixed in the prototype |
|---|---|---|---|
| 1 | No menu bar: one `File` tool button; no keyboard access (Alt+F), no menu-to-menu hover | 3 tools | yes: a real menu bar, `File  Tools  Help` |
| 2 | About in File | 3 tools | yes: Help > About... |
| 3 | Parameters only in the RMP, in File | RMP vs others | yes: Tools > Parameters... in the three |
| 4 | `Open mission...` vs `Open...` for the same action | Player vs others | yes: `Open...` |
| 5 | `Mission Settings...` (title case) vs `Scenario properties...` (sentence case) | RMP vs Editor | yes: `Mission settings...` |
| 6 | Shortcuts work but are not shown in the menu | 3 tools | yes: shown (`Ctrl+N`, `Ctrl+O`, `Ctrl+S`, `Ctrl+Shift+S`) |
| 7 | No Exit command | 3 tools | yes: File > Exit, Ctrl+Q (asks to save as the window's X does) |
| 8 | File name in the header (Player) vs status bar (others) | Player | yes: status bar, left, in the three |
| 9 | Main action blue in the RMP; no common colour for "the main action" (params' Save is a plain button) | RMP, dialogs | yes: role `primary`, green, in the three and in the dialogs |
| 10 | A destructive button red-filled (scenario `Remove`), plain elsewhere (`Remove` flight plan, `Delete` kept result) | Editor vs RMP | yes: role `danger`, red outline, the same everywhere |
| 11 | Six reds, five ambers, four greens, seven greys for the same meanings | all | yes in the chrome: one red, one amber, one green, three text greys (tokens); the 3D views' and badges' colours left as they are |
| 12 | Section titles bold mixed case with a colon vs group titles plain | within each tool | yes: both are legends in small capitals, no colon |
| 13 | Validation in `darkgreen` / `darkred` (unreadable on a dark panel), invalid JSON in pink | Editor | yes: green / red of the tokens, invalid field red-filled |
| 14 | Manoeuvre vector boxes tinted over white | Editor | yes: tinted over the value box's black (the same share of the axis colour) |
| 15 | A sector list row reset with an invalid `QColor()` (black, not the list's colour) | RMP | yes: `QBrush()` (no visible change in the classic look) |
| 16 | Native widgets (white boxes) next to dark overlays on the 3D views | 3 tools | yes: one dark palette; the overlays use the same tokens |
| 17 | Media icons (play, pause) and the native ones mixed with text glyphs (`|<`, `>|`, `+`) | 3 tools | partly: media icons redrawn in the text colour; the glyph buttons kept (user's choice of symbols, 30 October 2026) |
| 18 | Switches for some on / off choices, check boxes for others | within the RMP | rule written (5.4); widgets not changed |
| 19 | The Player shows `No propagation yet`, a Scenario Editor state | Player | not changed (comes from the shared `sim_view`; see 9) |
| 20 | `Calculate` overlaps `|<` on a window narrower than about 1700 px | RMP | not changed (layout of the playback row, user decision 12 December 2026 on its place) |
| 21 | Dialog buttons | all dialogs | already consistent (Windows order: affirmative first, Cancel / Close last, right aligned); kept |
| 22 | `UI size - / +` at the bottom of the view's options (Editor, Player) vs at the top (RMP) | Editor / Player vs RMP | not changed (each panel's own order); listed for a later pass |

---

## 3. Principles

1. **Chrome is quiet.** Dark neutral steps; the 3D view is the brightest thing on screen.
2. **Colour means something**, and one thing: green selected / on / main action, cyan focus, amber caution, red
   warning. The 3D views keep their own colour code (identity, views), which the chrome does not reuse for
   decoration.
3. **One control, one look**, its state by fill or outline only.
4. **Same command, same name, same place, same key** in the three tools.
5. **Nothing invented**: no new panels, modes or names; the windows keep their structure and the user's decisions.

---

## 4. Palette of the chrome (`ui/theme/tokens.py`)

| Token | Hex | Role |
|---|---|---|
| `BG_0` | `#0b0d10` | menu bar, status bar, header line, splitter handles |
| `BG_1` | `#14171b` | window background, selected tab |
| `BG_2` | `#1a1e23` | panels (group boxes), menus, tab bar, disabled button |
| `BG_3` | `#242a31` | button at rest |
| `BG_4` | `#2e353e` | button under the pointer |
| `FIELD` | `#07090b` | value boxes, lists, tables (black, as boxed values) |
| `FIELD_ALT` | `#0d1013` | alternate rows |
| `LINE` | `#30363f` | frames, separators |
| `LINE_2` | `#4b5562` | control borders at rest |
| `TEXT` | `#dde2e7` | values and commands |
| `TEXT_2` | `#99a2ad` | legends, labels, status text |
| `TEXT_3` | `#59626d` | disabled |
| `SELECT` | `#3fd581` | selected / on / engaged; the main action's border |
| `SELECT_FILL` | `#173d28` | selected fill, main action fill, highlighted row |
| `SELECT_HOVER` | `#1f5134` | main action under the pointer |
| `FOCUS` | `#4fc6dc` | keyboard focus, the box being edited |
| `CAUTION` / `CAUTION_FILL` | `#f0b23a` / `#3a2b0c` | caution (e.g. "mission locked" banner) |
| `WARNING` / `WARNING_FILL` | `#ff5a52` / `#3d1412` | warning, destructive buttons, invalid value |
| `TOGGLE_ON` / `TOGGLE_OFF` | `#3fd581` / `#3c444f` | switch track (a view's colour still overrides when the tool sets it) |

Contrast (WCAG, on `BG_2`): `TEXT` 12.8:1, `TEXT_2` 6.5:1, `TEXT_3` 2.7:1 (disabled only), `SELECT` 8.8:1,
`WARNING` 5.5:1, `CAUTION` 8.9:1.

## 5. Typography and control set

### 5.1 Fonts

- Text: **Bahnschrift** 9 pt (DIN 1451; shipped with Windows 10 and 11); fallback Segoe UI.
- Values typed in boxes (spin boxes, line edits): **Consolas** (Windows); fallback Cascadia Mono, DejaVu Sans Mono.
- Legends (group titles, section titles of the options): 8.5 pt, semi-bold, **capitals**, `TEXT_2`, no colon.
- Body text stays mixed case (as Orion); no capitals for commands, list items or messages.

### 5.2 Buttons (one shape)

Square corners (2 px), 1 px border, 24 px high, 10 px side padding.

| State | Fill | Border | Text |
|---|---|---|---|
| rest | `BG_3` | `LINE_2` | `TEXT` |
| hover | `BG_4` | `TEXT_2` | `TEXT` |
| pressed | `BG_0` | | |
| checked (an option chosen) | `SELECT_FILL` | `SELECT` | `TEXT` |
| focus | | `FOCUS` | |
| disabled | `BG_2` | `LINE` | `TEXT_3` |
| role `primary` (the window's / dialog's main action) | `SELECT_FILL` | `SELECT` | `TEXT`, semi-bold |
| role `danger` (Remove, Delete) | `BG_2` | `WARNING` | `WARNING`; `WARNING_FILL` on hover |

A button gets its role by `setProperty("role", "primary" | "danger")`; nothing else to style.

### 5.3 Value boxes and combos

Black `FIELD`, `LINE_2` border, monospace values; `FOCUS` border while edited; read-only and disabled on `BG_1` with
`TEXT_3`. Spin box arrows in a 15 px column on the right, `BG_3`; combo arrow in an 18 px column. An invalid value:
`WARNING_FILL` with a `WARNING` border. Tinted boxes (manoeuvre vectors): their axis colour mixed over `FIELD`.

### 5.4 Switch or check box (the rule)

- **Switch** (`controls.Toggle`): an immediate on / off of what is **shown** (the views' options). Track `TOGGLE_ON`
  / `TOGGLE_OFF`, white knob; in the Scenario Editor and the Player the track keeps the view's colour (user's
  decision, 30 October 2026).
- **Check box**: a **value of the document** (a mission option saved in the file) or the choice of list items.
  A black square, filled green with a black check mark when checked: an annunciator lit.
- Radio buttons: the same black square made round.

### 5.5 Panels, tabs, lists

- Group box: `BG_2` panel, 1 px `LINE` frame, no rounding; its title a legend above its top-left corner.
- Tabs: flat, `BG_0`; the selected tab `BG_1` with a 2 px `SELECT` line on top (as a lit portal name).
- Lists, tables, trees: `FIELD`, `FIELD_ALT` alternate rows, header in `BG_2` with `TEXT_2` text; the selected row
  `SELECT_FILL`.
- Scroll bars: 11 px, no arrows, `LINE_2` handle.
- Progress bars: `FIELD` trough, `SELECT_FILL` chunk with a `SELECT` leading edge.
- Overlays drawn over a 3D view: `#0e1114`, `LINE_2` edge, `TEXT`.

## 6. Layout rules

1. **Top edge: the menu bar**, the same in the three tools: `File  Tools  Help`.
2. **Under it, the header line only when it holds something** (the RMP's mode tabs); otherwise none.
3. **Left: the work column** (forms, options); **centre / right: the 3D view**, as today.
4. **The main action** of a mode is the only green button of the window; it stays where the user put it (RMP:
   left end of the playback row).
5. **Bottom edge: the status bar**, left to right: the document's name (`KKV test.json`, `*` when modified), its
   validation / state, then the background work (progress).
6. **Dialogs**: buttons right aligned, Windows order: the affirmative action first (green when it is the main one),
   then the other actions, `Cancel` / `Close` last; a destructive action is `danger`.
7. **Panels' titles** are legends (capitals), short, the names the tools already use.

## 7. Menu structure and shortcuts (common)

| Menu | Item | Shortcut | Editor | RMP | Player |
|---|---|---|---|---|---|
| File | New / New... | Ctrl+N | yes (`...`: asks the scenario's properties) | yes | - |
| | Open... | Ctrl+O | yes | yes | yes |
| | Save | Ctrl+S | yes | yes | - |
| | Save as... | Ctrl+Shift+S | yes | yes | - |
| | (document commands) | | Scenario properties..., Export mission at t..., Record run..., Open run... | Mission settings..., Radar configuration >, Export > | - |
| | Exit | Ctrl+Q | yes | yes | yes |
| Tools | Parameters... | | yes | yes | yes |
| Help | About... | | yes | yes | yes |

Rules: `...` when the command asks something before acting; sentence case; the same name for the same action; the
shortcut shown in the menu; a command not available is greyed, not hidden (as the Editor already does before a
file is open).

## 8. Behaviour rules

- Menus open on click and follow the pointer from one top-level menu to the next (menu bar); Alt+F / Alt+T / Alt+H.
- Hover lightens a control (`BG_4`, border `TEXT_2`); it never changes its size or its text.
- Focus: a cyan border, on buttons and boxes alike.
- Disabled: `TEXT_3` text, `LINE` border, no hover; never hidden when its place is fixed.
- The wheel never changes a value (unchanged: `controls.wheel_scrolls_page`).
- No animation, no transparency, no shadow.

## 9. Changes per tool (prototype)

Common (`ui/theme/`, new package): palette tokens, generated stylesheet (images for the arrows and the check mark
drawn at start into `cache/ui/theme/`), dark `QPalette`, fonts, Fusion style with the media icons redrawn in the
text colour, switches' and overlays' colours, legends in capitals (`chrome.Legends`), menu bar (`chrome.install_menu_bar`:
File tidied after the window fills it, Tools, Help, Exit / Ctrl+Q), `theme.pick` for the inline styles,
`RADAR_THEME=classic` / `--classic-ui`.

- **Scenario Editor**: menu bar; the header line hidden (it held only File); `Remove` as `danger`; validation in the
  tokens' green / red; invalid JSON field; vector boxes tinted over black.
- **RMP**: menu bar (the header keeps the mode tabs, the File button hidden); mode tabs from the sheet; `Calculate`
  green; "mission locked" banner caution-coloured; partial result banner warning-coloured; flight plan `Remove` and
  kept result `Delete` as `danger`; Parameters' `Save` as `primary`; the sector list's colour reset fixed.
- **Player**: menu bar; `Open mission...` named `Open...`; the file name moved to the status bar; the header line
  hidden.
- Not changed: every 3D view, the view buttons' colours (they name the views), the source badges' colours (they are
  annunciators with their own code), the profile and timeline charts (white paper), the playback glyphs, positions
  decided by the user.

### 9.1 Open points for the user

1. The switches in the view's colour (blue / green / orange) or always green (`SELECT`)?
2. The profile and timeline charts on white paper, or redrawn on the dark field (their colours are data: to decide
   with the user)?
3. The Player's `No propagation yet` status (from `sim_view`): hide it in the Player?
4. `UI size - / +`: same place in the three tools (top of the options, as in the RMP)?
5. The `Calculate` / `|<` overlap below ~1700 px wide.
6. When `ui/suite/` becomes `ui/common/`: two imports in `ui/theme/` follow (`controls`, `params_window`).

### 9.2 The user's answers (13 December 2026)

1. The switches keep the colour of their view (blue / green / orange).
2. Everything dark: the profile and timeline charts redrawn on the dark field (their data colours kept, checked for
   contrast) -- to do.
3. The Player's `No propagation yet` status stays.
4. Yes: `UI size - / +` at the same place in the three tools, and so are the view options and the shared menus
   (same panel, same order, same position) -- to do.
5. (Calculate / |< overlap) and 6. (imports after ui/suite -> ui/common): handled at the merge.

## 10. How to compare

```
python scenario_tool.py "scenarios/KKV test.json"            (rationalised)
python scenario_tool.py --classic-ui "scenarios/KKV test.json"   (former look)
set RADAR_THEME=classic   (Windows cmd, then any .bat: former look; unset: rationalised)
```

Screenshots: `Documentation/game_ui/rationalised/before_*.png` and `after_*.png`, made by
`Documentation/game_ui/rationalised/make_screenshots.py before|after` (real windows for a few seconds each: the 3D
view needs a real OpenGL window).
