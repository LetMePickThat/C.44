# Rationalised UI: specification of the windows' chrome

Status: merged into main on 13 December 2026 (`76fc581`; written first as a prototype on a branch of the agent's
worktree). Later sections record later decisions and supersede the earlier ones where they differ: the current
colours, fonts and sizes are those of `ui/theme/tokens.py` (sections 12-13). Sections 1-10: the rationalised
look (v1). Section 11: the mission-software look (v2, branch `ui-mission-v2`), which replaces v1's palette and
controls after the user's verdict on v1. Scope: the chrome of the three tools:
menus, header lines, buttons, switches, value boxes, panels, tabs, status bars, dialogs, fonts and their colours.
**Out of scope and unchanged**: the 3D views' own colours (bodies, tracks, identity colours, plots, beams, volumes,
background, view frames), every computation, model, parameter value and behaviour of the radar and the simulation.

The three tools:

| Tool | Entry | Window | Main content |
|---|---|---|---|
| Scenario Editor | `scenario_tool.py` | `ui/gui/scenario_window.py` | `ui/common/scenario_tab.py`, `sim_view.py` |
| Radar Mission Preparation (RMP) | `main.py` | `ui/common/main_window.py` | `prep_tab.py`, `profile_tab.py`, `results_tab.py`, `scene_view.py` |
| Radar Mission Player | `radar_player.py` | `ui/gui/player_window.py` | `sim_view.py`, `radar_layer.py` |

This document is not the earlier proposal (`Game_UI_proposal.md`, rejected by the user as "too LLM in its design",
never kept in the repository):
no new window structure, no modes, no invented panel names, no decoration. It keeps the three windows as they are and
gives them one set of rules, taken from what the reference displays actually do.

---

## 1. What the reference displays do

Images in `Documentation/game_ui/Reference images/` (not in the repository). Only what can be seen in them is
written here.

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
`scenarios/TEST_MOON_RV_ATTACK.json`; the fast estimate paused, so the RMP shows `ESTIMATE PAUSED - PLAN RUNNING`; the Player's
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

v1 values, superseded by v2 (11.3) and then by section 12 (every surface `SURFACE` `#000000`); the current values
are those of `ui/theme/tokens.py`.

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
5. **Bottom edge: the status bar**, left to right: the document's name (`TEST_MOON_RV_ATTACK.json`, `*` when modified), its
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

Since (13 December 2026, in the code): Tools also holds `Full Screen` (F11) and `FPS counter` in the three tools
(`chrome.install_menu_bar`), and the Player's Tools holds `Radar model >` (RT-6: real-time model, mission plans,
RULES LIGHT online); the menus are no longer in a bar at the window's top but in the pause menu (section 13).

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
6. When `ui/suite/` becomes `ui/common/`: two imports in `ui/theme/` follow (`controls`, `params_window`) (done at
   the merge, `f185953`).

### 9.2 The user's answers (13 December 2026)

1. The switches keep the colour of their view (blue / green / orange).
2. Everything dark: the profile and timeline charts redrawn on the dark field (their data colours kept, checked for
   contrast) -- done in v2 (section 11.4).
3. The Player's `No propagation yet` status stays.
4. Yes: `UI size - / +` at the same place in the three tools, and so are the view options and the shared menus
   (same panel, same order, same position) -- done in v2 (section 11.4).
5. (Calculate / |< overlap) and 6. (imports after ui/suite -> ui/common): handled at the merge.

## 10. How to compare

```
python scenario_tool.py "scenarios/TEST_MOON_RV_ATTACK.json"            (rationalised)
python scenario_tool.py --classic-ui "scenarios/TEST_MOON_RV_ATTACK.json"   (former look)
set RADAR_THEME=classic   (Windows cmd, then any launcher started from it, app/*.bat: former look; unset: rationalised)
```

Screenshots: `Documentation/game_ui/rationalised/before_*.png` and `after_*.png`, made by
`Documentation/game_ui/rationalised/make_screenshots.py before|after` (real windows for a few seconds each: the 3D
view needs a real OpenGL window). No longer made again since section 12 (user): they show the look of their day.

---

## 11. Mission-software look (v2)

Branch `ui-mission-v2` (from the v1 branch), 13 December 2026. The user's verdict on v1: *"better than the original,
but not yet satisfactory. It looks too much like a computer application, and not enough like mission software
embedded in a ship."* And on the first invented designs: *"too LLM"* (no glow, no corner brackets, no chamfers, no
decorative grids, no buzzword titles). v2 keeps every window's structure, every name and every decision of the user;
it changes how the chrome reads.

Reference images: `Documentation/game_ui/Reference images/` (main checkout; the Orion captures now in its `ORION/`
sub-folder: `ORION/Capture d'écran 2026-12-13 1238xx.png`, written `ORION/...123811` below).

### 11.1 What makes the references read as embedded (and v1 as a desktop application)

Looked at in every image, the differences with v1 were:

| # | Embedded display (seen) | v1 (desktop) |
|---|---|---|
| a | The work surface is **black**; the frame round it is a **neutral grey bezel**; no blue tint (Orion all captures, F-35 `1716842622281.jpg`, Virginia `US_Navy_..._(SSN_774)...jpg`, TMA `ModNavalWar-camp-scen-tma1_s1.webp`) | blue-grey panels `#1a1e23`, a "dark mode" of a desktop app |
| b | The top of a page is a **band**: page name, time, the active page lit green (Orion `ORION/...123811`: `Flight.PFD | G 034/22:15:23 | Flight.Abort`; TMA: `TARGET MOTION ANALYSIS ... HDG SPD DEP`); commands are **keys in a fixed row** (F-35 portal keys `TWS CMDS ACS FLCS LIGHTS SFD`; SimCWP `1108122965.jpg`: two rows of equal flat keys) | an OS menu bar: `File Tools Help` as plain words |
| c | **Soft keys**: one rectangle, a frame, the legend in capitals; state by fill (TMA `APPLY RESET DELETE SNAPSHOT`; F-35 boxed `FCR`, `HSD`; Orion `Norm` green-filled, `ORION/...123907`) | mixed-case desktop buttons with 2 px rounding |
| d | Each panel has a **title strip** across its top (Orion `eProc-1`, `EPS.Sum`, `GNC.Switch` bands, `ORION/...123849`, `...123907`; IRIS `66a7ba42...EchoGuardCapture...jpeg` header band) | a small legend floating above a frame (a Windows group box) |
| e | **Values in monospace**, in boxes, **green** when live (Orion `Vi 0.03`, `H 1250`, `-1556`, `ORION/...123827`; Virginia: every value green; F-35 MFD stroke font; TMA digits) | proportional font, light grey values |
| f | **Data entry** marked: editable values boxed with steppers and an outline colour (TMA amber boxes with small steppers; F-35 cyan keypad, `1716842622281.jpg`) | Windows spin boxes with raised arrow buttons |
| g | **Column heads** in small grey capitals on a band (SimCWP MTCD list; IRIS track table) | mixed-case header sections |
| h | **Status strip** at the bottom in framed cells (Virginia: `DG Normal`, `Shutdown initiated by: ...`; IRIS: coordinate cells at the bottom) | a desktop status bar (plain text) |
| i | **No desktop widget idioms**: no pill switches, no scroll bars with arrows, no file/folder icons in menus | iOS-style pill switches, Windows menu icons (page, folder, floppy) |
| j | Lines 1 px, square corners, no gradient, no glow, no shadow (all) | radius 2 px |

### 11.2 The rules (each with the image it comes from)

| # | Rule | From |
|---|---|---|
| M1 | Black display surface (`DISPLAY` `#050606`, boxes `FIELD` `#000000`) inside a neutral grey bezel (`BEZEL` `#141618`); greys without blue | a: Orion `ORION/*`, Virginia, F-35 `1716842622281.jpg` |
| M2 | **Top band**: the menu bar drawn as a row of boxed **function keys** in capitals of equal size (`FILE  TOOLS  HELP`), the menus still real menus (Alt+F, hover from one to the next) | b: F-35 portal keys, SimCWP top rows |
| M3 | **Page title** at the right end of the top band: the tool's name in capitals, monospace, lit green (the page shown) | b: Orion `ORION/...123811` (`Flight.Abort` in the green band), TMA title |
| M4 | **Menus as a framed command page**: black, 1 px frame, monospace items, the item under the pointer green-framed and filled, **no icons** | i; Orion pop-up `He X-feed Valve` (`ORION/...123849`) |
| M5 | **Soft keys**: every push / tool button flat, square, 1 px frame, legend in capitals (Bahnschrift SemiCondensed); engaged: green fill + green frame; main action green; destructive: red frame. A key whose legend holds a value (a digit: `Calculate: ... (t = 330 s)`, `|<`, `x100`) keeps it as written | c: TMA keys, Orion `Norm`, F-35 boxed legends |
| M6 | **Page keys**: the RMP's modes (tabs) are boxed keys of the same family, the page shown green-filled | b, c: Orion green active page band, F-35 boxed selected portal |
| M7 | **Panel title strip**: each group box a black panel whose top edge is an 18 px grey strip carrying its legend in capitals | d: Orion `eProc-1`, `EPS.Sum`; IRIS header band |
| M8 | **Values in monospace** (Consolas): boxes, tables, lists, trees, menus, the Info table, the alerts | e: Orion, F-35, TMA |
| M9 | **Live values green** in their black box (`DATA` `#5fe39a`); read-only boxes light grey; the box being typed in **cyan**-framed | e, f: Orion boxed values, Virginia; F-35 cyan data-entry keys |
| M10 | **Steppers** of spin boxes and combos: bare small triangles in a 12 px column, no raised button; brighter under the pointer | f: TMA steppers |
| M11 | **Column heads** in small grey capitals on the band | g: SimCWP, IRIS |
| M12 | **Status band**: the status bar's cells each framed on black, the validation lit as an annunciator (`SCENARIO VALID` green frame, invalid red frame and fill) | h: Virginia bottom strip, IRIS |
| M13 | **Switches** keep their view's colour (blue global, green ship, orange orbital; RMP blue: its global view; user 9.2-1) and are drawn as a **square track and square knob**; check boxes stay square annunciators lit green; scroll bars 7 px bars without arrows or track | i, j |
| M14 | **Colour = meaning only**: green selected / engaged / live value, cyan data entry, amber caution, red warning; the views keep their own colours | all; v1 section 3 |
| M15 | **Same layout in the three tools**: top band (function keys, page title) / the work column left of the 3D view with the **3D VIEW panel at its top** (views + Recenter view, UI size, then the sections) / the view / the status band (user 9.2-4) | b; the user |
| M16 | **Charts on the display's black**: dim grid, grey legends, data colours kept, any data mark under 3:1 on black lightened in its own hue (user 9.2-2) | a |

Not taken, on purpose: Orion's chamfered key corners and slanted title-band separators, F-35's hatched warning
frames, coloured glows, the bezel's screws (the user: no gimmicks); a magenta selection (Orion uses it for one step
of a procedure; the tools have no equivalent).

### 11.3 Palette v2 (`ui/theme/tokens.py`)

The surfaces below were replaced by section 12 (`BEZEL`, `BAND`, `KEY`, `DISPLAY`, `FIELD`, `FIELD_ALT` all
`SURFACE` `#000000`, `KEY_HOVER` `#1c1f22`, `TOGGLE_OFF` `#3d4248`) and the fonts by Lucida Console 10 / 14 pt
(section 12); lines, text levels and the meaning colours are unchanged in `ui/theme/tokens.py`.

| Token | Hex | Role |
|---|---|---|
| `BEZEL` | `#141618` | window background, splitter handles |
| `BAND` | `#25282c` | top band, status band, panels' title strips, column heads, RMP page row |
| `KEY` / `KEY_HOVER` | `#2b2f33` / `#3a3f44` | soft key at rest / under the pointer |
| `DISPLAY` | `#050606` | panels, menus, disabled keys |
| `FIELD` / `FIELD_ALT` | `#000000` / `#0a0b0c` | boxed values, lists, tables / alternate rows |
| `LINE` / `LINE_2` | `#383c41` / `#6c7279` | panel frames, grid / frames of keys and boxes |
| `TEXT` / `TEXT_2` / `TEXT_3` | `#e6e8ea` / `#9ca2a8` / `#5b6066` | values and commands / legends / disabled |
| `DATA` | `#5fe39a` | a live value in its box |
| `SELECT` / `SELECT_FILL` / `SELECT_HOVER` | `#3fd581` / `#17542d` / `#1f6c3a` | selected, engaged, main action, page title |
| `FOCUS` | `#4fc6dc` | the box being typed in, keyboard focus |
| `CAUTION`, `WARNING` (+ fills) | `#f0b23a`, `#ff5a52` | unchanged from v1 |

Contrast (WCAG) on `FIELD`: `TEXT` 17.1, `TEXT_2` 8.2, `DATA` 12.9, `SELECT` 11.1, `FOCUS` 10.4, `WARNING` 6.8,
`CAUTION` 11.1, `TEXT_3` 3.3 (disabled only). `TEXT` on `KEY` 11.0, on `SELECT_FILL` 7.3; `TEXT_2` on `BAND` 5.7.
Fonts: Bahnschrift 9 pt (text), Bahnschrift SemiCondensed (keys and legends in capitals), Consolas 9 pt (values).

### 11.4 What changed per tool

Common (`ui/theme/`): tokens v2, stylesheet v2 (rules M1-M14), `chrome.install_menu_bar` adds the page title and
strips the menus' icons, `chrome.Legends` puts keys, page keys, function keys and column heads in capitals through
their font (the code's texts untouched), `controls.Toggle.SQUARE` (the switch's square shape, set by the theme; the
classic look keeps the rounded one), the switches' on-colour no longer overridden (their view's colour, user 9.2-1),
`theme.chart()` / `theme.mark()` for the charts, `theme.tint_text()` for the tinted vector boxes.

- **Scenario Editor**: top band `FILE TOOLS HELP` + `SCENARIO EDITOR`; the 3D VIEW panel moved above the Info box,
  `UI size` on its second line (was at the bottom under a `UI` title); value boxes green monospace; status band cells
  (`TEST_MOON_RV_ATTACK.json`, `SCENARIO VALID` lit, preview state, progress).
- **RMP**: top band + `RADAR MISSION PREPARATION`; the modes as page keys (`MISSION PREPARATION  PROFILE  RESULTS`)
  on the band under it; the 3D VIEW panel unchanged in place and order (it was already the model); the Profile tab's
  chart and the Results' scheduler timeline on black (`after_v2_charts.png`); switches blue again (v1 had made them
  green: user 9.2-1).
- **Player**: top band + `RADAR MISSION PLAYER`; the 3D VIEW panel above the Info box with `UI size` on its second
  line, as in the two other tools; `No propagation yet` kept in the status band (user 9.2-3).
- **Classic look** (`--classic-ui`, `RADAR_THEME=classic`): unchanged, except the layout decision of 9.2-4 (3D VIEW
  panel on top, UI size on its second line in the Editor and the Player), applied in both looks as a decision of the
  user on the tools, not on the look.

Screenshots: `rationalised/after_v2_*.png`, the same windows as `after_*.png`, plus `after_v2_charts.png` (the
profile chart and the scheduler's timeline drawn on **synthetic** data, to check their colours: no profile and no
replay was computed). Script: `rationalised/make_screenshots.py after_v2`.

### 11.5 Open points (defaults [D] applied)

1. **No clock in the top band** [D]. Orion, TMA and IRIS show the time in the band; the host's clock would show
   2026 in a 2050 mission. Alternative: the mission time of the instant shown (it is in the playback row today).
2. **Dialogs stay OS windows** [D] (Parameters, Mission settings, sector editor, About, the timeline): themed as
   pages (black, keys, title band in the header), but with the Windows frame. Turning some into in-page panels (e.g.
   Mission settings as a page of the RMP's column) changes the structure: to decide one by one.
3. **The window's own title bar** (Windows) stays [D]. A frameless "console" window (the band as title bar, its own
   minimise / close keys) is possible; it would also change how windows are moved and snapped.
4. **Status-band font**: the cells keep the body font (Bahnschrift) [D]; monospace there truncated labels whose
   width the tools compute before they join the bar.
5. **Value colour**: green for every editable value [D] (Orion); TMA uses amber for editable values and green for
   the computed ones, but amber is the caution colour here.
6. **Keys in capitals** except when the legend holds a digit [D]; the view buttons (`GLOBAL VIEW`...) are in capitals
   and keep their view colours.
7. **The RMP's badges** (`ESTIMATE PAUSED - PLAN RUNNING`, the source badges) keep their own colours (annunciators
   with their own code); the narrower right column wraps the first one on two lines at 1600 px.
8. The `Calculate` / `|<` overlap and the `ui/suite` -> `ui/common` imports: at the merge (9.2-5), unchanged (the
   imports followed at the merge, `f185953`).
9. The Results tab: its side column squeezes the 3D VIEW panel's switches at 1600 px (already so in v1,
   `after_prep_results.png`); its keys `Monte-Carlo`, `Cancel`, `Report`, `Verify...` keep their desktop icons
   (from the code, not the menus): to remove with the user's OK.
10. The 3D views' own overlays (fps counter, labels, the Results view's light background) are the views' colours:
    unchanged by rule.

## 12. User's changes (13 December 2026)

- **One plain background** instead of nested boxes in shades of grey: every surface is the display's black
  (`tokens.SURFACE`); the work areas are divided by lines and frames (a panel is a 1 px frame with its legend set in
  its top line; bands and table heads divided by a line, no fill); only the pointer's hover lights a key.
- **No boxes at all** (user, 13 December 2026, on the Orion pages): the panels lose their frame; a zone is divided
  from the next by a line (its top line, the splitters' lines), its legend underlined in white as Orion's
  "Control Failures"; values are underlined, not boxed (the line turns cyan while typed); lists, tables and the Info
  page have no frame; table heads are underlined words; the status band's cells are divided by vertical lines; a
  pair of settings has no box round it. Only the keys keep a frame (Orion's "Auto Abort", "MECO Target").
- **Switches become coloured keys**, as the view buttons TRUTH / RADAR / BOTH: pale in their colour when off (25 %),
  full when on, white legend; a two-way choice is two keys side by side, the chosen one full
  (`controls.Toggle.BUTTON`, set by the theme; the classic look keeps the sliding switches).
- **DejaVu Sans Mono for every text**, the 3D views included (`ui/theme/vtk_font.py`; font files and licence in
  `assets/fonts/`).
- Known: at 1600 px wide the Scenario Editor's three columns squeeze the view options (a few keys clipped); wider
  windows show them whole.
- **Option keys all the same size** (user, 13 December 2026): legend in capitals, condensed (`controls.KEY_LEGENDS`,
  e.g. "Display Ku plots" -> KU PLTS, "Display radar volumes" -> RDR VLMS; the others [D]), 9 characters wide
  (since: the standard key is 14 characters wide, `controls.STD_KEY_CHARS`, legends cut to `controls.KEY_CHARS` = 14,
  a sub-option key half of it, a longer legend widening a key by half keys); the former text in the tooltip, before
  its explanation. Off: dark in a grey frame; on: dark green in a light green
  frame (as TRUTH / RADAR / BOTH). A two-way choice is two such keys; the "partial" legend beside a pair is PART.
- **Lucida Console in 10 and 14 points** (user, 13 December 2026: the font of NASA's study of the Orion displays'
  legibility under vibration, 13 November 2008): 10 pt for every text, 14 pt for the page title (since removed,
  section 13: `tokens.TITLE_PT` is kept but read by no code); a Windows system
  font, not shipped (DejaVu Sans Mono stands in where it is missing); the 3D views read a local copy without the Mac
  Roman character map (app/cache/ui/, not committed), else VTK draws "²" as "≤". Screenshots no longer made again
  (user): the prototype is checked by the user.

## 13. User's changes (13 December 2026, evening)

- **Earlier rules superseded the same day** (code as merged; sections 6, 9 and 11 describe the look before them):
  no page title (M3: the tool's name, with no action, removed from the top band, `e80bf1a`); File / Tools / Help
  first moved from the top band to the top of the left column (`chrome.keys_on_column`; the RMP's one bar follows
  the page shown, `chrome.keys_to`), then into the pause menu (below); **no status bar / status band** in any tool
  (M12, rule 6.5): the file's name is in the window's title only, the states and the background work's progress at
  the foot of the left column under a 1 px grey rule (`chrome.column_foot`, the Player's foot built alike in
  `player_window.py`; Scenario Editor: the validation, then the
  preview's state and its bar; Player: the radar's state and its bar; RMP: no foot), no start hints there; the RMP's
  Profile has a left column and its Results three columns (the view's options, the 3D view, the results), as the
  Player.
- **Section titles (option A):** a panel's title is set on its top rule, no underline; sub-section titles (OBJECTS,
  SHIP, RADAR, ENVIRONMENT) grey (`TEXT_2`), not bold (`ui/theme/qss.py`, `ui/common/view3d.title`). OBJECTS without
  "(truth layer)".
- **Pause menu** (`ui/theme/chrome.PauseMenu`): File / Tools / Help are no longer on screen; they are in a box at the
  window's centre (black, 1 px `LINE_2` frame, the look of the 3D view's centre notice), shown and hidden by Esc,
  shown while no file is open (title WAITING FOR MISSION FILE, else PAUSED - <file>), in the three tools. It does not
  pause the play. A native child window raised over the 3D view. Esc no longer leaves full screen (F11 / Tools).
- **Tools > FPS counter:** the 3D views' frame rate, off at start, not kept between sessions.
- **3D view's options:** the view keys stacked (GLOBAL / SHIP / ORBITAL VIEW, joined), RECENTER VIEW beside GLOBAL
  VIEW in the options grid's second column, then TAC DISP SIZE (the 3D view's texts and icons) and HMI SIZE (the
  whole HMI but the 3D view, 80-200 %, kept between sessions) as the grid's first lines (`view3d.options_grid(lead=)`);
  a pair's key level with its line's other key.
- **3D view with no scenario:** black (no skybox), the pause menu at the centre; while a mission loads, the centre
  notice (`ui/common/view_notice.py`, VTK 2D, one frame size) shows the loading's state and its progress bar until
  the radar is ready. Skybox off at start (`tool.display.view_common.skybox`).
- **3D view's options common to the three views** (VIEW-COMMON, user 14 December 2026, replaces "each view its own
  settings" of 30 October 2026): one set of options (`[tool.display.view_common]`, started from the global view's
  former profile); a change made in a view holds in the others, the three durations included (trails, orbital vector,
  track velocity: 30 s at start, user 14 December 2026). Each view keeps only its own button colour and its ship axes
  (`[tool.display.view_global / view_ship / view_orbital]`); the UI size stays common.
- **Option pairs** (OPT-PAIRS, user 14 December 2026): RDR VLMS | VLM DATA, S PLTS | S DATA, KU PLTS | KU DATA each on
  one line, the main key on the left; SHIP section: SHIP AXES | ARR ZONES, then RDR VLMS | VLM DATA. A main key off
  greys its second key (state kept, applied again when the main key is back on; the datablocks not drawn meanwhile),
  besides the radar keys' greying while no radar runs.
- **Axes marker:** a square of 96 px in the view's bottom left corner, thin lines, X / Y / Z in the HMI's red /
  green / cyan, grey letters (`view_notice.add_axes_marker`).
- **Event marks** on the trajectories as flat 2D points (not shaded spheres: their cost).
- **Columns of the Player:** options | ALARMS (`Alarms_panel.md`) | 3D view | INFO, the launch cells (titled VLS on
  screen, `Cells_panel.md`), RADAR STATUS (schematic in the commodity colours, `Schematic_colors.md`; V2, a plain table by face, 13.4). The dividing lines are drawn by the columns
  (`chrome.rule_handles`): a column left of the view on its right edge, one right of it on its left edge, so every
  panel's top rule meets its line; the splitter handles stay, with no line.
- **Message boxes:** no icon, no title bar (a normal window with its title taken off), grey 1 px border and square
  corners from the window manager; moved by dragging their body; every window's title bar dark.

### 13.1 Narrow screens (14 December 2026)

The columns were fitted on the 32:9 screen; on a 16:10 screen, the more so with Windows display scaling (1920 x 1200
at 150 % leaves 1280 logical px, at 125 % 1536; 2560 x 1600 at 150 % 1707), they were squeezed or pushed off the
screen. Causes: the 3D view's least width was its playback bar's (~800 px, the time label at its fixed width), not
its plotter's 400 px; the right column's least width is 220 px while the launch cells need ~680 px at their side, so
the splitter squeezed it and the cells were cut; the Player's fit asked for more than the window had (the view at 400
px at least on top of the two side columns' full widths); a window whose columns' least widths add up to more than
the screen is made wider than the screen when maximised, the right column off it; any column could be dragged to
nothing.

State: coded (`38f132c`), not yet seen on a narrow screen by the user (`MVP_progress.toml` task NARROW: doing).

What is done (a wide screen, the 32:9 one, is laid out exactly as before):
- `sim_view.SimView`: its least width is its plotter's (400 px); on a narrow window the playback bar's labels are cut
  first (Player and Scenario Editor).
- Player (`player_window._fit_columns`): wide enough, as decided (options, ALARMS, INFO / cells at their widths, the
  3D view the rest). Narrower: the 3D view gives way first down to 400 px; then ALARMS and the right column, in
  proportion to what each can give, down to their least widths (ALARMS: its content's; the right column: the cells at
  their least side, `CELL_MIN` x HMI SIZE); below that, the three in proportion to their least widths. The options
  column keeps its keys' width. The columns' least widths are set to the widths given and the room is never more than
  the screen's available width, so the window fits its screen; fitted again at each HMI SIZE (at once and once laid
  out) and when the window moves to another screen.
- `cells_panel`: the cell's side shrinks from the decided side (1.5 x a key's height) toward `CELL_MIN` only when the
  column is narrower than the cells need; the panel's height follows. Its minimumSizeHint is the width at the least
  side (the right column's layout then shrinks the cells instead of cutting them), decided_width the width at the
  decided side, the one the Player gives when there is room.
- No column can be collapsed by dragging a handle (Player, Scenario Editor).
- HMI SIZE is kept in the settings of the Windows account (`C44 / Radar HMI`), the same for every screen: on a small
  screen HMI SIZE 80-90 % is the way to have every column whole.

### 13.2 Middle-button pan in the global view (14 December 2026)

As in the other views (user): the follow of a centred body no longer undoes a middle-button pan. No follow while the
button is held; the pan is then kept as an offset from the body, which the view goes on following; Recenter view or a
new centre puts the view back on the body (`sim_view.SimView`, `e2e27a4`; checked on screen by the user,
`MVP_progress.toml` task PAN: done).

### 13.3 Tactical display and the view keys (14 December 2026)

The playback bar's view keys are TRUTH / RADAR DATA / TAC DISP (VIEW-TOGGLES, user 14 December 2026; BOTH removed):
three independent keys, any combination, never none (the last key on cannot be switched off); `SimView.view_keys`
{"truth", "radar", "tactical"}. RADAR DATA and TAC DISP are greyed until the radar runs. TRUTH: the scenario's
objects. RADAR DATA: the raw radar data (S and Ku plots, their datablocks, false alarms, beams, each by its key) and
the tracks as coloured dots with their labels. TAC DISP: the tracks as tactical symbols, with the right-click manual
classification; plots per their keys. RADAR DATA and TAC DISP both on: the tracks drawn once, as symbols. TRUTH with
either: overlaid. Track selection, trails, velocity vectors and labels follow their keys whenever RADAR DATA or TAC
DISP is on. The Player starts with TAC DISP alone (`tool.display.view_truth_on` / `view_radar_data_on` /
`view_tac_disp_on`): nothing is shown before the radar runs, TRUTH can be switched on; a view that never plays the
radar (Scenario Editor, mission preparation) starts with TRUTH alone.

Radar display keys at start (TACDISP-PLOTS, user 14 December 2026, `tool.display.radar_*`): S plots off, Ku plots
off, S and Ku plot datablocks on (a datablock shown only with its band's plots), beams off, false alarms off. The
plots are placed with the ship's position and attitude of their own detection instant (PLOT-FRAME, 14 December
2026: global view in ICRF, ship and orbital views turned from the ship's axes of their instant), as the track trails.

Manual classification (MANUAL-ID, user 14 December 2026): in TAC DISP a right-click on a track opens a menu Friendly
/ Hostile / Suspect / Neutral / Unknown and "Remove manual classification". The operator's identity overrides the
CMS's in the threat scoring (levels and radar resources follow); the track label shows it with an "M" (e.g.
`hostile M`), the track's Info "classification hostile M (operator)". A track symbol: frame and colour of its adopted identity (ship or
operator, `pending` by default), inner glyph the CMS's most probable class when its probability reaches
`tool.display.tactical_class_min_prob` (0.5 [D]), else the frame alone; a missing file falls back on the frame,
then on a dot in the identity's colour (`view3d.track_symbol`). Close tracks of one identity and shown class form a
multitrack as the objects do (GROUPING switch); size: TAC DISP SIZE. Nothing from the truth (ids, identity, class)
reaches a track's symbol; clicking a track keeps RADAR's selection (`sim_view.SimView._track_symbols`).

### 13.4 RADAR STATUS V2 (14 December 2026)

The user found RADAR STATUS hard to read (14 December 2026): the abbreviations of V1 (TX S, TX KU, PROC, MEM, LOOK,
DET, FA, LOST, CONF, REJ, ECL, LAT95/REQ, TWS, SKY dB, ATT SINCE T_NAV, /MIN OPEN LOST DROP) with implicit units, and
a schematic (arrows, commodity colours) that does not help reading the state. Decisions of the user: organised by
face as V1 (F0-F3 and all faces), but readable; delivered beside V1 (`ui/common/radar_status_v2.py`, a third sub-key
**V2** after SCHEM / TABLE on the box's title line); V1 (`radar_schematic.py`, `radar_status.py` table) kept until
the user validates V2 on screen, then removed. The schematic stays the view at start meanwhile.

Design rules (STATUS-V2):

1. Full words for every label, never an abbreviation (the face names F0-F3 and the band names S / Ku excepted).
2. The unit of each row in a unit column just left of F0 (%, /s, /min, s, deg, dB; none for a count or a word).
3. A tooltip on every row: the definition, how the All column is made, the source (counter or model); the column
   headers and the legend have theirs.
4. No schematic, no bar, no arrow: a plain grid. Rows = quantities in titled sections (Transmission, Processing,
   Heat, Detection, Confirmation, Tracking, Drift, Plan); columns F0 F1 F2 F3 All. All = rates summed, transmit times
   the mean of the faces, loads / heat / latency the worst face. The ship's own figures (tracks, lag, attitude) in
   the All column alone; words (classes, top threat) span the value columns; the plan lines take the whole width.
5. Colour only tells a state, on the value: normal = text colour (`T.TEXT`), warning = amber (`T.CAUTION`), alarm =
   red (`T.WARNING`), no data = grey (`T.TEXT_3`); a legend line at the bottom. The plan lines keep the colour the
   Player gives them (as V1).
6. Every figure of V1 kept, each once. V1's graphics without a figure are not carried over: the bars, the 60 s
   sparklines of the ALL FACES column, the TWS / Ku and top-threat split bars, the coolant / power arrows.
7. The same data and refresh as V1: `RadarStatusPanel.update_status` digests the radar layer's figures once
   (`radar_schematic.digest`, shared with the schematic) and hands them to V2 (`set_digest`); nothing is computed
   again.
8. The column's width kept: the label column takes the room the value columns leave (value columns 5 characters,
   unit column 4); a label that does not fit wraps on whole words, its values on its last line, so the panel grows
   in height on a narrow screen instead of cutting a word. The font is the application's (HMI SIZE), the margins
   follow its scale; the colours are `ui/theme` tokens.

Thresholds (those of V1, now out of the code where they were in it): a load (transmit time S / Ku, processing,
memory) warning from `tool.display.status_load_warn` (0.80), alarm from `status_load_alert` (0.95); thermal buffer
warning from `thermal.shed_p5_frac` (0.8), alarm from `shed_p4_frac` (0.9) or at overheat; load shedding P5
warning, P4 alarm; overheat alarm; lost looks and tracks lost warning above 0; latency 95 % warning above the
required; track lag warning above `tool.display.status_lag_warn_s` (0.5 s); attitude change warning above
`tool.loop.drift_att_alert_deg` (1 deg); sky noise warning beyond +/- `tool.loop.drift_sky_alert_db` (0.5 dB); top
threat warning at level 2, alarm from 3.

| Section | Label | Unit | V1 | Definition (All column) | Source |
|---|---|---|---|---|---|
| Transmission | Transmit time S | % | TX S | Share of the scenario time the face transmits in S band, last second played (mean) | `live_load.LiveLoad.status` tx_S |
| Transmission | Transmit time Ku | % | TX KU | The same in Ku band (mean) | tx_Ku |
| Processing | Processing load | % | PROC | Operations per second of the executed dwells against the face's processing capacity (worst) | load |
| Processing | Memory traffic | % | MEM | Memory traffic of the executed dwells against the memory bandwidth (worst) | mem_frac |
| Heat | Thermal buffer | % | HEAT | Fill of the face's cooling-loop buffer (worst) | `RadarPlayer.thermal` |
| Heat | Load shedding | - | P5 / P4 tag | Search tier given up for heat: none, P5, P4 (worst) | `RadarPlayer.thermal` |
| Heat | Overheat | - | OVH / OVERHEAT | yes when the buffer is over full (any face) | `RadarPlayer.thermal` |
| Detection | Looks | /s | LOOK | Dwells transmitted, last second played (sum) | `RadarPlayer.rates` |
| Detection | Detections | /s | DET | Detections on real echoes (sum) | rates |
| Detection | False alarms | /s | FA | Detections on noise alone (sum) | rates |
| Detection | Lost looks | /s | LOST | Looks not transmitted, their direction out of every face's scan limit by the ship's rotation (sum) | rates |
| Confirmation | Confirmations | /s | CONF | Detections confirmed by their confirmation look (sum) | rates |
| Confirmation | Rejections | /s | REJ | Detections whose confirmation look found nothing (sum) | rates |
| Confirmation | Eclipsed confirmations | /s | ECL | Confirmation echoes lost, back while the face transmitted (sum) | rates |
| Confirmation | Latency 95 % | s | LAT95 | 95th percentile of the detection-to-confirmation delay (face of the largest ratio to its required) | `RadarPlayer.latency` |
| Confirmation | Latency required | s | REQ | The shortest required latency of the face's volumes (that face's) | `RadarPlayer.latency` |
| Tracking | Tracks held | - | TRACKS | Tracks held now (ship) | `track_stats_of` |
| Tracking | Tracks by search | - | TWS | Tracks kept up by the S search looks (track while scan) | tws |
| Tracking | Tracks by Ku | - | KU | Tracks kept up by Ku track updates | ku |
| Tracking | Tracks opened | /min | /MIN OPEN | Tracks opened, last minute played | opened_per_min |
| Tracking | Tracks lost | /min | /MIN LOST | Tracks lost (no update in time), last minute | lost_per_min |
| Tracking | Tracks dropped | /min | /MIN DROP | Tracks dropped on purpose (out of the domain of interest, cost cut-off), last minute | dropped_per_min |
| Tracking | Track lag | s | LAG | Lag of the tracks shown behind the engine's step (V1 showed it above 0.5 s only) | carried_s |
| Tracking | Most probable classes | - | CLASSES | Per class, the tracks whose most probable class it is | tracks' class_probs |
| Tracking | Top threat track | - | TOP | Track of the highest threat level and its level | tracks' level |
| Tracking | Top threat classes | - | TOP (split bar) | Its three most probable classes with their probabilities | class_probs |
| Drift | Attitude change since plan | deg | ATT SINCE T_NAV | Angle the attitude turned since t_nav, the plan's fixing instant (ship) | radar layer drift (M18) |
| Drift | Sky noise vs plan | dB | SKY dB | Real sky noise of the recent looks minus the plan's | radar layer drift (M18) |
| Plan | (the plan lines) | - | PLAN | The plan played, as the Player gives it | sim_view |
