# Radar mission-preparation tool: decision journal

> **Translation in progress (started 29 November 2026).** This file is the English rewrite of
> `Choix_architecturaux.md`, built section by section. Until it is complete, the French file stays the reference for
> the parts not yet translated; this file replaces it once the history (§11) is fully translated.

This journal records the decisions that shaped the tool and the radar model: the working method agreed with the user,
the organisation of the software, the operator's mission model, the open points, and the history of every decision,
question by question, with its reasons. It does not describe the model as it stands: that is the role of the single
reference `Documentation/design/radar_design.tex` (and `.pdf`), in which every model section also gives its validity,
its limitations and the tests that verify it. The values of the parameters, with their status, source, readers and
history, are in `Documentation/Tracabilite_des_parametres.md`, generated from `radar_system.toml` at every full test
pass. The progress of the work is in `Documentation/Feuille_de_route.md`.

> **Warning.** The missions of `tests/missions/` are **test missions** and the values of `tests/snapshots/` are
> **frozen test values**. They only serve to detect regressions of the code. They are neither requirements nor
> performances of the radar, whose real capabilities are not established.

> **Source of truth.** The values quoted here are those of `radar_system.toml` at the date of each entry. When they
> differ, the file is the reference: this journal explains choices, it does not replace the file.

---

## Contents

1. [Purpose of the tool and working method](#1-purpose-of-the-tool-and-working-method)
2. [Software architecture](#2-software-architecture)
3. [The single parameter file](#3-the-single-parameter-file)
4. [Test bench](#4-test-bench)
5. Parameters, derived quantities, models and formulas: moved (see below)
6. [Operator's mission model](#6-operators-mission-model)
7. [Open points](#7-open-points)
8. [History of the decisions](#8-history-of-the-decisions)

Sections 5 to 8 of the former French journal (system parameters section by section, derived quantities, models and
formulas, tool settings) and its sections 10.1 and 10.2 (roadmap and provisional dispositions) were removed when the
journal was rewritten in English (user, 29 November 2026): the parameters are traced by the generated document, the
models and formulas are described by the single reference, and the roadmap with its dispositions lives in
`Feuille_de_route.md`. Their French text remains in the git history.

---

## 1. Purpose of the tool and working method

### 1.1 Purpose

The aim is a tool in which the operator prepares a mission, which is then **validated against the constraints and
resources of the whole radar system**: radio frequency, scheduling, power, heat, computing and the others. A link
budget alone is not enough.

### 1.2 The radar modelled

- A space-borne AESA radar with **four faces** spread at 90° around the axis of the ship, all tilted by 25° toward the
  nose. The model is called the lighthouse model: the axis of the ship is vertical, with the nose at the zenith.
- A **fully digital** architecture: one analogue-to-digital converter per transmit-receive module (TRM) and per
  polarisation, a digital true time delay in every TRM, receive beams formed by computation.
- **S band, 2.60 to 2.93 GHz** (2.7 to 2.9 GHz until step 3.1): search, that is the detection of new targets.
- **Ku band, 13.5 to 14.5 GHz**: confirmation of the detections and active tracking.
- Each face is a dual-band tiling of **196 TRSAs**. A TRSA is a tile of 25 × 25 Ku TRMs and 5 × 5 S TRMs, and the
  TRSAs are laid out in an octagon.

### 1.3 Method (rules set by the user)

| Rule | Content |
|---|---|
| Roadmap | Phases 0 to 6, followed step by step from session to session (`Feuille_de_route.md`). |
| Explain before coding | Before each step, restate its purpose, its inputs and its outputs, then obtain the user's agreement. |
| Ask for every variable | For each step the value of every variable is asked of the user; none is chosen silently. |
| Global file | All system variables live in a single file that can be edited quickly (§3). |
| Test values | Test missions and frozen values are never presented as references or performances. |
| Group by topic | Everything about one subject is treated in one place (same step, same block of questions); a value that depends on another is set after it (rule set at step 1.3). |
| Technology values | **Credible but optimistic assumptions for 2050-2060** (rule set at step 1.3). When a range is proposed, **its optimistic end** is kept; for a criterion or a margin the optimistic end is the least strict, and this is said (rule set at step 1.5). |
| Scenario simulator and architecture | The radar simulator will be part of a **global scenario simulator** (rule of step 1.5). **Since step 3.0, a four-layer architecture** separates the **truth** (known only to the simulation) from the **knowledge** (what the ship knows): global simulation (orbits, objects, Newtonian propagation), converter (truth into the ship frame for the RF simulation; navigation message for the radar computer), **radar computer** (what the tool does: it knows only its navigation and its detections, keeps the volumes on the ship, schedules, chooses the waveforms), RF simulation (plays the orders of the computer against the truth). Volumes and sky are given in a **mission frame**, and the computer applies the rotation by the attitude. The prototype `RADARv5/SIMULATOR` is only a proof of concept: nothing is taken from it. |
| Adjustable values | The values may still change (for instance a wider playable band if the TRMs progress): everything that depends on them is **computed** from the file, and the loader refuses an inconsistent combination with a clear message (rule set at step 1.4). |
| Sources | The `RADARv5` folder is **obsolete**: it is a source neither of values nor of models (rule set at step 1.4). |
| Commits | On request only ("c, p" = commit and push). One commit per step; **since step 3.1, one commit per pass** when the user asks. **Since 23 October 2026 (P5)**: full suite, frozen values, impact report and cost table **at most once a day, or every two days, on the user's request** (test protocol); at an intermediate pass, the self-test and the new or touched unit tests, the commit saying so ("full suite not run"), the intermediate state also noted in `JOURNAL.md`. |
| Work by passes | Heavy steps are coded in **passes with a pause** after each one (the user's request, because of the token budget): the state and the next pass are written down (§1.5) before each pause. |
| Computing time | **Rule changed on 25 October 2026 (user's decision)**: the rule of absolute precision (step 3.1: "the precision of the model is never reduced to save time") is **removed**, the tests taking too much time and machine resources. Approximations are allowed if they **do not denature the model**: each one is proposed with its measured or estimated effect on the results and its gain of time, then validated by the user. Outside the mission preparation, the global scenario simulator will probably need still simpler approaches for real or near-real time. |
| Test protocol | **Decided on 23 October 2026.** Three levels, chosen and launched by `python tests/run_tests.py`, which gives the reason and the line to put in the commit message: **N1** the self-test and the tests under 10 s (last known duration); **N2** N1 plus the tests that pytest-testmon finds touched by the modified Python code, plus those depending on the modules that read a modified `[tool.*]` entry, **never the tests of the frozen values** (`tests/test_snapshots.py`, the user's option b: they run nearly all the code, so testmon would select them at every change; an unintended regression is seen at the next N3); **N3** the whole suite, then the cost table, the impact report, the frozen values and the journal. **Frequency (user's decision, 23 October 2026, evening)**: the full battery (N3) runs **at most once a day, or every two days**, when the user asks; more than 30 min of tests is unacceptable and work on the model comes first. Between two N3, nothing runs without the user's agreement: at most an N1 or a few targeted tests are proposed, with their duration. **Measured progress**: `tests/.progress.txt` and, for the N3, a global progress bar (`tests/.n3_progress.txt`, weighted by the durations of the last pass): self-test, cost table, every test case computed **once** in its own process and kept with the fingerprint of the code, impact report (`tests/.impact_last.md`), whole suite; the refreeze (`update_snapshots.py`, instant from the computed cases) remains a decision taken after reading the report. **Shortened N3 (user's decision, 12 November 2026; the previous N3 lasted 155 min)**: the longest tests check the same thing on reduced cases; the cases run two at a time with four optimiser processes each while the suite without the frozen values runs on four processes; the snapshot tests follow the impact report; the cost table is rebuilt only when stale. **N4** (since 14 November 2026, on demand only): the flexibility battery. **Since 29 November 2026** the N3 also records the readers of the parameters and regenerates the traceability document at its end. |
| Mission parameters | The needs of a mission (ranges, revisits, targets of the volumes) are set in the mission preparation by the operator, not while building the tool; the test missions are not needs (for example B2_AUTOPROT at 20 km). |
| Neutrality of the repository | The (public) GitHub repository mentions **no AI assistant nor its publisher**: not in the files, the names of files or folders, nor in the commit messages (no "Co-Authored-By" line nor "generated by" signature). The history was rewritten on 22 October 2026 to remove such lines. Local exclusions go through `.git/info/exclude`, never through `.gitignore` (rule set on 18 October 2026, recalled on 22 October). |
| Target classes | The classes of the library are **class means**, not the data sheet of a weapon: the adversary's armament is unknown, and every value of a plausible range is possible. For a threat the **middle** of the range is kept (the optimistic end applies to our technology only), and everything can be overridden per sector (rule set at step 2.4). |
| Languages | **English is the default language of the project (user, 29 November 2026)**: code, comments, interface, `radar_system.toml`, the journals and the documentation are in English. The exchanges with the user are in French. The French documentation written before that date is being rewritten in English. Concise answers. |
| Locked values | A value of status V never changes without the user's explicit agreement. |

### 1.4 Resuming the work in a new session

Nothing decided lives only in a conversation.

| Where | What |
|---|---|
| `Documentation/design/radar_design.tex` and `.pdf` | The single reference of the model, in English: the radar, every model with its equations, assumptions, validity, limitations, verification and code. Kept up to date at the steps that change the model; built with three passes of pdflatex, the auxiliary files outside the repository (on the main PC MiKTeX is installed for the user, `%LOCALAPPDATA%/Programs/MiKTeX/miktex/bin/x64/pdflatex.exe`). |
| `Documentation/Tracabilite_des_parametres.md` | Generated at the end of every N3 (`tools/gen_param_trace.py`): every parameter with its value, unit, status, date, source, readers in the code, documentation section and history of its changes. |
| `Documentation/Choix_architecturaux.md` (this journal) | The working method, the software architecture, the mission model, the open points and the history of the decisions, question by question. |
| `Documentation/Feuille_de_route.md` | The roadmap, the progress and, for each step, the decisions taken and the items referred from other steps. |
| `radar_system.toml` | The values themselves; the `source` field of every entry summarises its justification. |
| Header of `core/radar_model.py` | The change log of the model (V6.0.0 to V6.53.2) and what each version changed. |
| `tests/snapshots/JOURNAL.md` | Every refreeze of the frozen test values and its causes. |
| Memory of the assistant (outside the repository) | Local to each machine and **not shared**: it is only a shortcut. Everything needed to resume is in the repository (this table, §1.3, §1.5, §1.6); when they differ, the repository is the reference. |

Resuming on another machine:
1. `git clone https://github.com/LetMePickThat/C.44.git`, or `git pull` in the existing repository (the work is done on
   `main`). After the rewrite of the history on 22 October 2026, an old clone must be realigned: `git fetch` then
   `git reset --hard origin/main`, if it has no local work to keep.
2. Python 3.11 or later (tested with 3.13), then in `app/`: `python -m pip install --user -r requirements-dev.txt`
   (it includes `requirements.txt`, pytest and **pytest-xdist**, which is indispensable since `pytest.ini` runs the suite
   in parallel). On Windows with the Microsoft Store Python, add the `Scripts` folder of the user packages to the PATH
   to run `pytest` directly, otherwise use `python -m pytest`. Git has no identity configured on these machines: commit
   with `git -c user.name="LMPT" -c user.email="72825026+LetMePickThat@users.noreply.github.com" commit ...` and push with
   `git push origin main`.
3. Check the installation: `python core/radar_model.py --selftest`, then `python -m pytest -q` from `app/` (everything
   must pass, see §4).
4. Start the tool: `python main.py` from `app/`, or the launcher `Radar Mission Preparation.exe` at the root of the
   repository (`app/Radar Mission Preparation.bat`); the scenario editor has its own launcher.
5. Read `Feuille_de_route.md` (progress table: the next step), §1.5 (pending work) and §1.6 (working knowledge), then
   follow the procedure of a step.

Procedure of a step:
1. Restate the purpose, the inputs and the outputs of the step.
2. Ask the questions variable by variable, grouped by topic, and wait for the decisions.
3. Code: entries in `radar_system.toml` (value, unit, status, source, date), the version of the model and its change
   log at the head of `core/radar_model.py`, the self-test and `tests/test_physics.py`.
4. Rebuild the table of the fast estimate when it is stale: `python tools/gen_cost_table.py` (the caches of the
   pattern and of the structure rebuild themselves; commit them when they change).
5. Read the impact report, `python tests/impact_report.py` (key figures, waveforms and confirmation modes that change),
   and write it down in `tests/snapshots/JOURNAL.md`.
6. Refreeze the values, `python tests/update_snapshots.py`, on the user's decision, then run the tests of the level
   wanted by `python tests/run_tests.py` (test protocol, §1.3).
7. Update the reference, this journal and `Feuille_de_route.md`, then check by a search that every modified passage is
   present (§1.6).
8. Commit and push on request (§1.3: neutral message, no assistant signature). The hash of the commit of a step is
   reported in the progress table of `Feuille_de_route.md` at the next documentation commit.

### 1.5 Pending work outside the roadmap (updated on 29 November 2026)

| Topic | State | What to do |
|---|---|---|
| Duration of the test suite | Solved. The gap seen on the laptop (up to 3.5 times slower on battery, precise cause not identified) came from the machine, not from the code. Since 22 October 2026 the suite runs in parallel (pytest-xdist); reference durations in §1.6. | To compare two machines, time `mission_example` sequentially (§1.6), on mains power and in performance mode. |
| Commit hashes | 2.4 `008d583`; 2.5 `baeadcf`; 3D geometry V6.10.1 `9ea4985`; 3.0 `22114fd`; parallel tests `146cae9`; 3.1 P1 `90555d8`; wider S band `b4be91e`; 3.1 P2 `cd97216`; computing time X1-X5 `f6a526c`; 3.1 P3 `b0dbc09`; 3.1 P4 `f8fa433`; 3.1 P5 intermediate `d19829e`; then 5.2 P6 `78ba4e1`, 5.2 P7 `db1af20` (refreeze `bb2e170`), 5.3 P1 `37bcd0c`, 5.3 P2 `8565545`, 5.3 P3 `ed15e4a`, 5.3 closed `57ffac7`, 5.4 M1 `94514cb`, M2 `fd028f8`, M3 `e07619c`, chain requirement `fbac987`, returns V6.33.0 and decisions V6.34.0 with refreeze and phase 6 S1, S2, S5 `bc30175`, phase 6 S3a `6f4efce` (the rest in the progress table of `Feuille_de_route.md`). | — |
| Next step | **State on 29 November 2026: step 5.7 closed, RF model frozen at V6.53.2**, snapshots refrozen (`7fcd263`). Step 5.6 under way: the reference rewritten in English and completed as the model note (`0eb9ec7`), parameter traceability coded (`531bc27`, first collection of the readers at the next real N3). Local work of 14 November 2026 (pumps, expansion of the TRSA gap, superseded by the deferral to V2 of 19 November) kept in a `git stash` on the main PC at the user's request. | **Resume**: finish the English rewrite of the documentation (this journal, then the roadmap, the notes and the other documents), then the remaining deliverables of 5.6 (frozen reference cases, operator manual), each framed with the user before it is written. |
| Local backups of the history rewrite | On the laptop only: branch `backup-before-rewrite` and `refs/original/`, kept at the user's request; a `git stash` of local cache files (27 October 2026). | Delete them when the user says so; nothing to do on another machine. |
| Files rewritten by the laptop | `core/structure_cache.npz` (and sometimes `core/cost_table.json`) are rewritten by the calculations of the laptop; a refreeze there also rewrites `tests/snapshots/model.json` with noise in the last digit. | On the laptop: do not commit them, restore `model.json` if the "model" case has not changed. On the main PC, point 4 of the procedure applies (commit the caches when they change). |
| Documentation of step 2.4 | Part of the updates of this document (header, modules, count of entries, CFAR and coherence lines) had not been applied in commit `008d583`; caught up with step 2.5. | Check at every step that each replacement in the documentation was actually applied. |
| Local copies outside the repository | `PROJECT_CONTEXT.md`, `README.txt`, `radar_params_restore.md` at the root, excluded by `.git/info/exclude`: older than the roadmap, replaced by `Documentation/`. | Do not commit them; they may be missing on another machine without consequence. |
| Building the executable | Deferred (decision of 19 October 2026): the present layout (`main.py` + `core/` + `gui/`, launchers that install `requirements.txt` at the first start and run `pythonw`) stays as it is until delivery. At delivery: PyInstaller in one folder (about 400 to 700 MB with VTK and Qt), zipped outside the repository, a script `tools/build_exe.bat`, possible antivirus false positives. | Propose nothing before the user announces the delivery. |

### 1.6 Working knowledge (to resume in the same way)

**How to work with the user.**
- The user is a radar expert, French-speaking, and expects concise answers. Validation comes block by block ("validé", "tout
  validé") and the coding starts with "go". "c, p" or "cp" means commit and push.
- For each variable a figure is proposed with its range, and the decision is the user's. For our technology the optimistic
  end of the range is taken; for the threats and the environment the **median**, or a class mean. A value the user does
  not give is never chosen silently: it is asked again.
- The user asks questions of substance during a step (for example the use of the target classes, the definition of the
  GO-CFAR). They are answered before going on, and the answer is recorded in the history (§8).
- Gaps and errors are reported at once in the account of the work (for example the dimension of the antenna cone, the
  incomplete documentation of step 2.4).

**Pitfalls met (to avoid).**
- Windows PowerShell 5.1 writes TOML with a UTF-8 byte-order mark that `tomllib` refuses: write the files in UTF-8
  without BOM (from Python), with LF line endings in the repository.
- An edit of the documentation by text replacement can fail silently: check by a search that every modified passage is
  present before the commit.
- When inserting code before a cached function, check that the `@functools.lru_cache` decorator stays on the right
  function: `solve()` must stay around a millisecond.
- The `cProfile` profile of a mission and the reference times below detect a regression quickly. For a long
  calculation, `py-spy dump --pid <pid>` shows where it is without stopping it, and `py-spy record --subprocesses` also
  profiles the frequency processes.
- Do not restore `core/structure_cache.npz` from git during a pass: when the parameter file has changed, every process
  then rebuilds it at every calculation (26 % of the time measured on 23 October 2026). It is rebuilt at the full pass.
- An `lru_cache` that is too small empties itself constantly when the search space grows (8 lattice steps at P5:
  672 000 recalculations for 104 000 distinct laws): check `cache_info()` after every widening.
- In the Git Bash shell, long heredocs and backslashes in inline scripts are altered: write edit scripts to a file
  with the editor, then run them (29 November 2026).

**Reference times.** The full pass N3 takes about one hour on the main PC at the frozen version (63.0 min on
29 November 2026, cases two at a time); an exact calculation of a demanding lunar instant takes 39 to 52 min; the
mission-preparation test case `mission_example` runs in about one minute. Older reference times (October 2026,
models V6.11 to V6.13) are kept in the git history of this journal.

**Derived files** (§2.2): `antenna_cache.json` and `structure_cache.npz` rebuild themselves when their inputs change,
and are rewritten only for the default parameter file. They are versioned: commit them with the step that changes
them. `cost_table.json` and the frozen values are rebuilt by hand (procedure, points 4 to 6).

**Behaviours of the tool worth knowing.**
- A mission without new keys behaves as before each step (neutral defaults: GENERIC class, no object, no jammer, no
  Faraday rotation).
- The interface keeps the keys it does not edit yet.

**Design assumptions given by the user (to keep in mind).**
- Self-protection volume: the last protection against small objects (micrometeorites, KKVs, micro-debris) of 0.01 to
  0.1 m²; the shortest range of interest is **2 km**; the saturation of the converters is acceptable if the
  unsaturated range stays of the order of a few km (it is 0.5 to 1.3 km over that range). No real volume has a range
  limited to 20 km (step 3.1, block B).
- Panel: its composition is entirely derived by the code within the present family; the checks of a revised
  composition (fit on the panel of the 3D model, end-to-end test) will be made at a real revision (open point of
  `Feuille_de_route.md`).
- Ku multibeam is a matter of latency, not a lever of the budget; the capacity of the beamformer and the computing
  belong to step 4.4.

---

## 2. Software architecture

### 2.1 Modules

The modules and their roles are listed in the reference (`radar_design`, section *Software*), which is kept up to date
with the code. The principles that do not change are these: `core/` holds the whole model and has no Qt dependency;
`gui/` holds the PyQt5 interfaces with their 3D views (PyVista); `sim/` holds the global scenario simulator (format,
propagation, attitude, ephemerides, geometry seen from the ship, the single work file); `tools/` holds the command-line
tools (cost table, comparison of the estimate with the exact calculation, robustness test, parameter traceability);
`tests/` holds the test bench (§4).

### 2.2 Derived files and their consistency

| File | Content | Guarantee of consistency |
|---|---|---|
| `core/cost_table.json` | Fallback table of the fast estimate: least energy per pointing against range, RCS, speed and angle, at the reference frequency, with the receive sidelobe option used. | Carries the fingerprint of the parameters; a test checks that it is current. To rebuild it: `python tools/gen_cost_table.py`. |
| `core/structure_cache.npz` | Per face, the blocked fraction and the ε·T of the parts hit on a (u, v) grid, and the directions of the structure seen from the centre of the aperture (step 2.5). | Fingerprint of the geometry (`[ship]`, tilt, azimuths of the faces, `[tool.environment]` settings). Recomputed automatically when it changes (about 20 s), rewritten only for the default parameter file. A test checks that it is current. |
| `core/antenna_cache.json` | Patterns computed for each band. | Indexed by a hash of all its inputs (build-up, options, n̄, `[tool.pattern]` settings and version of the algorithm). Recomputed automatically when its inputs change (about 8 s), **rewritten only for the default parameter file**: a trial on a modified copy does not touch the cache of the repository. A test checks that it is current. |
| `Documentation/Tracabilite_des_parametres.md` | The traceability of the parameters (29 November 2026). | Generated at the end of every complete N3 from the parameter file, the readers recorded and the git history; carries the stamps of the values and statuses, which a fast test compares with the file. |
| Local caches (outside the repository) | Cost profiles, instant profiles, recalibrations, flight plans, time profiles, the cases of the N3 (`tests/.case_cache`), the readers of the parameters (`tests/.param_reads`). | Stamped by the values of the parameter file (`core.params.values_stamp`) and, for the cases, by the fingerprint of the code; excluded by `.git/info/exclude`. |

### 2.3 Technical choices

| Choice | Reason |
|---|---|
| Python 3.11 at least | `tomllib`, which reads TOML, is in the standard library since this version. |
| NumPy, and SciPy where it is needed | The Bessel functions J₀ and J₁ and the zeros of J₁ of the patterns are coded directly (step 1.1, decision Q4); SciPy serves the track model (discrete Riccati equation, matrix exponential, step 3.3) and the HiGHS solver of the allocation rule (step 5.2 R1). |
| Parallel processes for the optimiser | The calculation is pure Python and CPU-bound; threads would be throttled by the GIL. The pool of processes is started once per session. |
| Per-process caches | Recalculations from the interface and sectors that share a threat reuse the results already computed. |
| Symmetry of the octagon in `antenna.py` | The array factor becomes a real sum of cos·cos over one quadrant, and each cut reduces to a matrix product. Without it the Ku calculation (122 500 elements) would be too slow. |
| Numba when installed | Compiles the sums of the body noise and the kernels of the propagator, with the same formulas in double precision; the NumPy path gives the same results to 10⁻¹⁴. |

---

## 3. The single parameter file

| Decision | Value kept |
|---|---|
| Format | TOML (step 0.1). |
| Organisation | **A single monolithic file**, `radar_system.toml`: the system sections first, then a separate `[tool.*]` block for the settings of the tool. |
| Format of a system entry | `name = { value, unit, status, source, date }`. The five keys are mandatory and the loader refuses an incomplete entry. |
| Statuses | **V** = locked by the user. **D** = derived or proposed, to confirm. **?** = known conflict between sources, to settle. |
| Units | `"-"` for a dimensionless number, `""` for a boolean or a text. |
| `[tool.*]` settings | A bare value or a full table. They do not describe the radar: they are search grids, rasters, caches and defaults of the interface. |
| Editing | In the file, or from the parameter window of the tool (step 5.5, 13 November 2026): a system entry edited there returns to status D with the date of the edit. |
| Another file | Environment variable `RADAR_PARAMS=<path>`, inherited by the processes of the optimiser. |
| Review | Every value was validated one by one at review 0.3; the additions of each later step were validated during that step; at the closure of step 5.7 (block E, 20 November 2026) every proposal was settled except three reserved for the second version. |
| Readers | With `RADAR_PARAM_TRACE=<directory>` every read is recorded with its module and function (29 November 2026); the N3 uses it for the traceability document. |

**Count at the frozen version V6.53.2 (29 November 2026): 825 entries, of which 501 describe the radar system and the
scenario simulator (498 V, 3 D, no "?") and 324 are settings of the tool.**

---

## 4. Test bench

| Element | Choice |
|---|---|
| Tools | `pytest` and `pytest-xdist`, declared in `requirements-dev.txt`. **Parallel execution** (22 October 2026, `pytest.ini`): the tests are independent (their own inputs, `tmp_path`, parameter files passed to sub-processes through `RADAR_PARAMS`); the derived caches are written atomically (temporary file, then replacement); the tests that use the `runs` fixture stay in one process (`tests/conftest.py`), and that fixture computes the missions in parallel, one process per mission (the same result as the sequential run, checked by `test_parallel_run_equals_sequential`). Sequential run: `python -m pytest -n 0`. |
| Family 1: frozen values | `tests/test_snapshots.py`. Every numerical output of the tool is compared at a **relative tolerance of 1e-9**. |
| Family 2: physics and invariants | `tests/test_physics.py` and `tests/test_sim.py`. Laws that must hold whatever the values: R ∝ σ^¼, R ∝ P^¼, consistency of the number of pointings, of the caches, of the Cramér-Rao bound, of the sidelobe options, and many more. The self-test of the model is kept. The reference names, for every model, the tests that verify it. |
| Flexibility battery (N4) | `tests/test_flexibility.py`, on demand only: the whole chain with a larger array, a smaller one and more TRMs per TRSA (14 November 2026). |
| Test missions | `mission_example` (in JSON and in CSV), `mission_veille500`, `mission_redundancy_demo`, `mission_synthetic_mix`, `mission_sky_demo` (step 1.5: a sky with the Sun, the Moon, the limb of the Earth and a galactic frame), `mission_target_library` (step 2.4: one sector per target class, plus an overridden KKV), `mission_environment` (step 2.5), `mission_frames` (step 3.0: low Earth orbit at 400 km, ship pointed at the nadir, one sector per frame, inertial sky). The first two were recovered from the git history. |
| Impact report | `python tests/impact_report.py`, before every refreeze: key figures and, for every test mission, the search waveforms and confirmation modes that change. |
| Refreeze | `python tests/update_snapshots.py`. Every refreeze is recorded in `tests/snapshots/JOURNAL.md` with its cause and the waveforms or modes that changed. |
| State | About 360 tests at the frozen version; the full pass N3 takes about one hour (§1.6). |

---

## 6. Operator's mission model

This section lists the keys of a mission as the operator gives them. Their effect on the calculation is described in
the reference; the defaults come from the parameter file (`[tool.mission_defaults]` and the system sections).

### 6.1 Global settings

| Key | Default | Check |
|---|---|---|
| `eps_min_deg` / `eps_max_deg` | −90° / +90° (no limit) | Elevation window of the mission, sent to the scheduler. The physical floor is about −55°. |
| `face_elec_mw` | 2.0 MW | Optional cap of the power of a face (one value or one per face); strictly positive and at most the feeder of the face, 8 MW. |
| **`realloc_mode`** (5.2 P7) | `PRIO_SEARCH` since 11 November 2026 (was `NONE`) | `NONE`, `PRIO_SEARCH` or `PRIO_TRACK`: who receives the free margin, and who keeps its specification in saturation. |
| **`load_ceiling`** (5.2 P7) | 0.80 | In ]0, 1]: the largest use of the binding resource, beyond which lies a safety reserve; a hard constraint of the allocation rule since 10 November 2026. Replaces `auto_alloc_max`. |
| **`spectrum_exclusions_ghz`** | absent | **Step 3.1 (A3, A4).** Forbidden spectrum: {"S": [[lo, hi], ...], "Ku": [...]}, in GHz; a signal must overlap no interval (guard margin 0: the operator includes it in the interval). |
| **`nav`** | absent (identity attitude, no orbit) | **Step 3.0.** One navigation message per evaluated instant (user's decision of 27 October 2026: no attitude envelope in the mission preparation; the history of the attitude is judged by the time profile along the linked scenario since 10 November 2026): `label`, `epoch` (ISO 8601, UTC, optional), `q_ship_to_icrf` [w, x, y, z], optional orbit (`central_body`, `r_km` and `v_kms` from the centre of the body, ICRF axes), `attitude_ref` (display only). With a linked scenario, the navigation of the instant comes from it. |
| **`sky`** | absent | **Step 3.0:** key `frame` = `ship` (default) or `inertial` (sky in ICRF axes, turned with the attitude). **Step 2.5:** also `jammers` (stand-off jammers) and, per body, `closing_mps` / `closing_spread_mps`. **Step 1.5:** `bodies` (id, type of `[sky.tb_k]`, `phi_deg`, `eps_deg`, `angular_radius_deg`, optional `tb_k`) and optional `galactic` (directions of the galactic pole and centre, 90° apart). Without a sky: cold sky and worst-case galactic background. With a linked scenario, the sky of the instant comes from it. |
| Mission settings of step 5.1 | from the file | Probability of confirming a true target, cumulative Pd and tolerated false alarms of the search, Pd of a track update, probability of discrimination, largest angular rate and acceleration of the ship, authorisation of the Ku burn-through (forbidden by default). |

### 6.2 Sector (watch volume)

| Key | Default | Role |
|---|---|---|
| `id`, `shape` | S01…, "box" | A box (φ, ε) or a cap (centre, radius). |
| **`frame`** | absent = `ship`; `inertial` for a new sector of the interface | **Step 3.0, revised on 12 November 2026.** Frame of the volume: `ship`, `inertial`, `equatorial`, `rtn`, `velocity`, `limb` (with `limb_alt_km`, 0 km by default). The frames `two_dir` and `track` were removed on 12 November 2026; a volume around a track is an inertial cap at its right ascension and declination. |
| `phi_min_deg`, `phi_max_deg`, `eps_min_deg`, `eps_max_deg` | 0°, 90°, 0°, 60° | Box. φ_min > φ_max is accepted and means a crossing of 0°. |
| `phi0_deg`, `eps0_deg`, `radius_deg` | 0°, 20°, 15° | Cap. |
| **`target_type`** | absent | **Step 2.4.** Class of the library. Absent: the RCS and Swerling case of the sector with the other values of GENERIC. A modified RCS or Swerling case becomes an override. |
| `rcs_m2`, `swerling` | 1000 m², 1 | Threat: frontal co-polar RCS (both bands) and declared Swerling case. With a class, these are optional overrides; without `swerling`, the fluctuation follows from the class and T₀. |
| `fluctuation`, `depol_db`, `length_m`, `rotation_dps`, `accel_max_mps2`, `optics_diameter_m`, `optics_f_ratio`, `optics_retro_eff` | those of the class | **Step 2.4.** Optional overrides of the values of the class (for example a KKV with countermeasures, or a decoy that imitates the optics). |
| `range_km`, `rr_target_s` | 2000 km, 30 s | Required range and revisit aimed at. Since step 2.3 the range is reached with a **cumulative** Pd over looks spaced by v_close_max × revisit; since model V6.46.0 the revisit is also a requirement on every direction. |
| `v_close_min_mps`, `v_close_max_mps` | 1000 and 5000 m/s | The largest speed sizes the migration, the Doppler and the time to impact. |
| `res_max_m` | 2 m | Required range resolution, **physical** since step 2.1 (widening of the weighting included). |
| **`fa_per_rr`** | 10 | **Step 2.3.** Tolerated false alarms per revisit (or per second, step 5.1). |
| **`range_min_km`** | 10 % of `range_km` | **Step 2.1.** Shortest range of interest: the blind range of the waveforms of the sector (search and Ku looks) must stay below it. Editable in the preparation since 13 November 2026 (0 = default). |
| `allow_ambiguous` | false | Allows an ambiguous range. Since step 2.5 the ambiguous trains are removed when a surface is in the main lobe of a pointing of the sector (folded clutter). |
| **`jammer_type`**, `jammer_erp_dbw_mhz` | absent | **Step 2.5.** Self-protection jammer carried by the target (SPJ class of `[jammers.*]`, optional override of its EIRP density): burn-through range. |
| **`objects_per_rr`** | 0 | **Step 2.5.** Real non-threatening objects (debris, satellites) seen per revisit, confirmed like targets. |
| **`tec_tecu`**, **`b_parallel_nt`** | absent | **Step 2.5.** Electron content (TECU) and magnetic field (nT) along the line of sight, given by the scenario: Faraday rotation as an output. |
| **`rx_sll_db`** | **−25 dB** | **Step 1.1.** Sidelobe level of the receive weighting of the volume, among −25, −30 and −35 dB, for the S search and the Ku confirmation and tracking of the volume. |
| `confirm_mode` | "auto" | auto, KU1+7, KU7 or S2. |
| `new_targets_per_rr` | 1 | New true targets per revisit: a **peak to absorb** since model V6.44.0 (just need, 12 November 2026), no resource reserved. |
| `tracking` | [] | Active-tracking brackets: r_min and r_max, number of targets (5, also a peak to absorb), period (2 s), angular zone (0.2°), σ_R (10 m), σ_V (5 m/s); optional `rr_min_s` per bracket (shortest period of the `PRIO_TRACK` reuse, 0.1 s by default). |
| **`rr_min_s`** | 1 s | **Step 5.2 (P4, P7).** Shortest revisit of the `PRIO_SEARCH` margin reuse, at most `rr_target_s`. |
| **`rr_max_s`** | derived | **Step 5.2 (P7).** Longest revisit before the critical saturation (floor of the search in `PRIO_TRACK`), at least `rr_target_s`; absent: the revisit at which the worst cumulative range falls to `range_min_km`. |
| **`popup`**, `popup_delay_s` | absent, 30 s | **Model V6.49.0.** The target of the volume appears instead of closing: detection by N looks at the same range within the delay. |
| **`limb_watch`**, `limb_h_min_km`, `limb_h_max_km` | absent | **Model V6.49.0.** Watch of a limb in the limb frame: the elevation band, range and revisit are derived at each instant from the altitude band of the targets. |
| `self_protection`, `search_priority` | false, 1 | Tier of the search of the volume: P1 for a self-protection volume, otherwise P4ₙ with the sub-priority n chosen by the operator (1 served first). |
| `max_wf_per_sector`, `short_tol`, `freq_ghz_candidates` | settings of the optimiser | Possible overrides per sector. Since step 3.1 (A9), `freq_ghz_candidates` is a **forcing** checked at load time: frequencies in the S band, at least one of which lets a signal of the search space fit outside the exclusions. |

### 6.3 Formats

- Since 11 November 2026 a mission lives in a **single work file** shared by the scenario editor and the mission
  preparation (sections mission, scenario, results with every exact calculation kept, profile). A mission alone can
  still be read and written as JSON (complete) or CSV (table of the sectors, with the tracking brackets in JSON in one
  column).
- The validation checks: unique identifiers, bounds of φ and ε, v_min ≤ v_max, strictly positive values, the target
  class (known) and its overrides, tracking brackets without overlap and within the range, `rx_sll_db` among the
  options, the sky (fields, known types or a given temperature, a consistent galactic frame), the navigation and the
  frame of each sector, and the keys of the later steps (margin reuse, appearing target, limb watch).

---

## 7. Open points

At the closure of step 5.7 (29 November 2026) every open point of the development received a destination, recorded in
the table "Open points to place in the steps" of `Feuille_de_route.md`, which is the reference. The points listed in
the former section 10.3 of this journal are kept here with their disposition, for the history.

- **(a)** The optimiser broke exact ties by rounding noise: a secondary criterion was needed (steps 3.1 and 5.2).
  [Already handled at step 3.1, E6, and found so at 5.7 B10.]
- **(b)** The number of faces, four, is written in the code. [V7, 5.7 B5.]
- **(c)** The S2 touch is outside the rule of the S roles; the TWS and PROMOTE roles were unused (step 3.2). [Phase 6,
  with the scheduler in flight; placed at the closure of 5.7.]
- **(d)** `pulse_scale` (formerly `power_scale`) was rounded to three decimals in the output of the optimiser. [Done at
  5.7 B11, V6.51.0.]
- **(e)** The table of the fast estimate is computed at 2.8 GHz only. [Handled by the recalibration of the estimate on
  the exact calculation, 5.5, V6.45.0; placed at the closure of 5.7.]
- **(f)** Gap lobes of the TRSAs (step 1.2), largely handled by bringing the gap down to 0.5 mm; in Ku at the top of the
  band the −30 dB option is held up to 68.5° (14.25 GHz) and 64° (14.5 GHz), the −35 dB option up to 62° (14 GHz),
  58.5° and 55°, flagged per sector. [V2, with the mechanics, 5.7 B14.]
- **(g)** `rx_taper_edge` = "inscribed" (status D) to confirm. [Confirmed, status V, 5.7 block E.]
- **(h)** Mass of the energy reserves (step 1.3): 122 kJ per face in S and 147 kJ in Ku, about 270 kg per face at
  1 J/g (2050 assumption), about 1.1 t for the four faces; no mass budget is planned. [Dropped, 5.7 B22.]
- **(i)** The 0.5 mm gap assumes materials matched in thermal expansion (step 4.2). [V2, 5.7 B16.]
- **(j)** `mission_detection_envelope.csv`, an obsolete artefact older than the roadmap (model V6.0.12), read by no code
  and with no generating tool: **deleted** on the user's decision (20 October 2026); it remains in the git history.
- **(k)** The mutual coupling at the edges of the tiles and the real pattern of the radiating element are not modelled
  (isotropic elements in the array factor; the sky integral takes an element in cos θ, nothing toward the back, since
  step 1.5). [V2, 5.7 B18.]
- **(l)** The couplings of the isolation (step 1.5: 90 and 120 dB between faces, −30 dB inside a TRSA) are orders of
  magnitude taken at the optimistic end; the faces are in each other's near field (Fraunhofer limit about 325 m in S):
  an electromagnetic simulation would be needed. [V2, 5.7 B19.]
- **(m)** The random amplitude and phase errors of the TRMs are not modelled (about 0.2 % of the power out of the lobe
  for 0.2 dB and 2° rms, negligible against the 2 to 5 % of the weighting for the sky noise). [Dropped, 5.7 B20.]
- **(n)** Correction made at step 1.5: during the questions, the noise figure of the converter had been announced at
  about 8 dB with 13 bits and +10 dBm. This was wrong: it stays at 20 dB, because 6 dB more full scale cost what the
  thirteenth bit brings. The system temperatures announced (144.5 and 230.8 K) were right. [Information.]
- **(o)** Drift of the rotation test of the sun at large angles (step 3.1, P5): the T_sys budget varies by 0.8 % at
  1.13°, 1.3 % at 1.57° and 1.4 % at 2.9° (blinded share below 0.5 %), growing steadily with the angle, which suggests a
  physical effect of the fixed faces. [V2, with the element pattern and the sky integral; placed at the closure of
  5.7.]

---

## 8. History of the decisions

<!-- TRANSLATION CURSOR: next part to translate is §11 of Choix_architecturaux.md ("Historique des décisions"), from
its first line (line 1322 of the French file on 29 November 2026) onward, in order. Each chunk is appended here, the
cursor moved after it, and committed. -->

