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

### Step 0.1: single parameter file (commit cc14375)
- All the constants were moved into `radar_system.toml` without a change of value. The names of the module constants
  were kept (model V6.0.13).
- The ε window of the mission became an argument instead of rewriting module constants.
- Choices: TOML, a single monolithic file, a separate `[tool.*]` block, entries with value, unit, status, source and
  date.

### Step 0.2: test bench (commit 1fb4bc7)
- Two families of tests, a relative tolerance of 1e-9, an impact report, `pytest` in `requirements-dev.txt`.
- Missions restored from the git history, as **test missions**.

### Step 0.3: review of every value (commits c5c2400 and e2ebb90)
A review in ten batches, plus the settings of the tool. Main decisions:
- Aperture derived from the build-up of the TRSAs; `eta_ohmic` raised to 1.0; `hpbw_factor` removed from the file.
- Scan reduced to the projection cos θ (exponent and loss law removed); radius of the sector computed.
- Power locked; the 8 MW can be shared among the faces (steps 4.1 and 5.2).
- Migration locked; multibeam at status "?".
- Coherence: t₀ and p without a source; clock jitter removed; provisional ceiling of 149 ms.
- Estimation: k_f and k_r at 0.6 (bound × 1.13).
- Band edge as a fraction of the band.
- T_sys in S and Ku derived from the receive chain, with the medians (154.3 K and 238.7 K).
- Ku losses detailed item by item, on the model of the S items.
- TRM power at the PA output, TX_chain detailed by component.
- Digital true time delay in S and Ku; S bi_max set at 200 MHz.
- Ku `eta_illum_tx` raised to 1.0; roles at status D.
- S/Ku bias as an absolute angle of 1.1 mrad; latency rule removed; ship validated.

### Step 1.1: real pattern of the antenna (20 October 2026)
| Question | User's decision |
|---|---|
| Q1, reference of the angle accuracy | **(a)** Cramér-Rao bound computed on the geometry, times a margin; margin of **1.13**. |
| Q2, receive sidelobes | Options **−25, −30 and −35 dB**, set **per volume** in the mission preparation, **−25 dB by default**, one setting per volume for S and Ku. |
| Q2 bis | Circular Taylor law n̄ = 5 fitted numerically; `eta_illum_rx` derived. |
| Q3, search lattice | **Option C**: transmit lattice on the real beam and a cluster of receive beams at a spacing of **0.5 HPBW_RX**. |
| Q4, computation | NumPy only, computed at load time, with a cache tied to the parameters. |
| Q5, scan | Circular beam in (u, v), widened as 1/cos θ in the scan plane; the least favourable axis kept for tracking. |
| Q6, Ku aperture | Shared, status V. |
| Q7, frequency of the computation | Once per band; the factor in λ/D does not depend on the frequency. |

Finding of the exploration: the η = 0.88 entered before gave only **−24 dB** of sidelobes on the octagon; a parabolic
weighting gives η = 0.83, not 0.88.

Effect on the test missions (test values only):
- pointings −26.8 %;
- range of WF-LRS −2.58 %: 7 099 → 6 916 km on ST at 2.8 GHz;
- S search energy about −18 %;
- Ku time −8 to −40 %, because there are fewer false alarms to confirm.

The detail is in `tests/snapshots/JOURNAL.md`.

### Step 1.2: active mismatch, grating lobes, far sidelobes, polarisation (20 October 2026)
| Question | User's decision |
|---|---|
| Q1, mismatch model | **(a)** Current sheet with a WAIM matched at θm, plus a grating-lobe term. |
| Q2, matching angle | **45° in S and Ku.** |
| Q3, width of the grating-lobe term | **g₀ = 0.02.** |
| Q4, direction of the margin | **(a)** Worst azimuth. |
| Q5, scan limits | **(a)** Locked; margin and loss displayed; alert beyond **3 dB per pass**. |
| Q6, application | In transmission **and** in reception, separate from the band-edge derating. |
| Q7, transmit polarisation | **Linear along e_v** (status D). Recall at step 3.3 that switching e_u / e_v is an option. |
| Q8, loss with the dual-polarisation receiver | **(a)** 0.5 dB kept as a provisional value for the recombination until step 1.5. |
| Q9, polarisation purity | Modelled, as an output only. |
| Q10, sidelobes | Computed over the whole visible region, with an alert when an option is not held. |

Findings of the step: with a 2 mm gap the real mean pitch (52.4 mm in S) reduced the grating-lobe margin to 0.35 % at
2.9 GHz and 75°, and the gap lobes of the TRSAs (−16.6 dB in Ku) prevented the receive options from being held at large
scan angles.

**Resulting decision:** gap brought down to **0.5 mm**, the compromise judged most acceptable (S: every option over the
whole sector; Ku: −25 dB everywhere). Every derived quantity followed: total area 13.2964 m², envelope 4.1675 m,
pointings −1.1 %, ranges unchanged.

Effect on the test missions (test values only):
- range of WF-LRS −1.48 % on boresight and −6.25 % at 70° (6 916 → 6 813 km on ST on boresight);
- energy per face +0.2 to +9.5 %, S time 0 to +19 %, Ku time −6 to +61 %;
- then, with the 0.5 mm gap: pointings −1.1 %, energy per face 0 to −4.9 %, ranges unchanged.

### Step 1.3: TRMs and transmit chain (20 October 2026)
| Question | User's decision |
|---|---|
| Technology | **GaN on diamond, micro-channel cooling** (description of V5.6.0); credible but optimistic values for 2050-2060. |
| Q1, budget | **Electrical**: every look costs E_RF / PAE; the face has P_elec × CHAIN_EFF. |
| Q2, PAE law | **(b)** η_sat × τ/(τ + t_edge) × [1 − a (d − d_ref)], d = τ/PRI, d_ref = 0.10, capped at η_sat. |
| Q2 bis, decrease with the duty cycle | a = **0.05 in S, 0.08 in Ku**. |
| Q3, saturated PAE | **0.80 in S, 0.65 in Ku.** |
| Q4, edge time | **0.2 µs in S, 0.1 µs in Ku.** |
| Q5, largest duty cycle | **0.65** in both bands, "even if it is not used". |
| Q6, longest pulse | **(a)** The buffer alone: 2.0 ms in S, 2.08 ms in Ku. Blind range referred to 2.1. |
| Q7, buffer | **Fraction 0.2; 25 J in S, 1.2 J in Ku** (the user's proposal, for very long pulses in very long range search). |
| Q8, recharge during a train and supply of the TRMs | **Option A**: the whole subject moves to step 4.1, with the bus, the storage and the sharing of the 8 MW. |
| Q9, dissipation | Computed as an output (per TRM, per face, per m²). |
| Q10, PAE against back-off | Referred to step 3.1. |

Rule of method set during this step: everything about one subject is treated in one place, and a dependent value is
set after those it depends on.

Effect on the test missions (test values only):
- range of WF-LRS +1.12 % (6 813 → 6 890 km on ST), through the lower droop of the buffer (0.24 → 0.04 dB);
- electrical energy per face −5 to −26 %, S time −20 to +66 %, Ku time −48 to +80 %;
- the 2 ms pulse is kept by several long-range sectors.

### Step 1.4: the band (20 October 2026)
| Question | User's decision |
|---|---|
| A1, edge law | **(a)** Raised cosine, core band in GHz for each band. (The former `rf_layer_s` table of RADARv5, an old S band of 3.0 to 3.75 GHz, is discarded: RADARv5 is obsolete.) |
| A2, values | **S: 2.74 to 2.86 GHz, 0.5 dB; Ku: 13.7 to 14.3 GHz, 0.5 dB.** |
| A3, sense of the loss | **(a)** Total round-trip loss. |
| A4, frequency of evaluation | **Averaged over the occupied spectrum.** |
| B1, occupation of the spectrum | **(a)** Strict rule: the signal must fit in the usable band. |
| C1, S instantaneous bandwidth | **200 MHz confirmed (V).** |
| D1, true time delay | **Explicit entry**, digital per TRM (V). |
| E1, 70° limit | **(a)** Kept. |
| Principle | The values remain adjustable (for instance a wider band if the TRMs progress): the code must absorb it. Everything follows from the file, the loader checks the consistency, and a test widens the S band to 2.6-3.0 GHz through the file alone. |

Effect on the test missions (test values only):
- the optimiser keeps 2.8 GHz (core band, no edge loss): energy per face 0 to −1.5 %, S time −2.0 to +0.5 %, Ku time 0
  to −7 %;
- the sector A3_HIBAND of `mission_redundancy_demo`, which forces 2.9 GHz (the upper edge), no longer has a playable
  waveform: it is kept as it is and exercises that case.

### Step 1.5: the receiver (21 October 2026)

Framing questions:

| Question | User's decision |
|---|---|
| Q1, phase noise of the oscillator | **Everything moves to 2.2**, with the coherence. |
| Q2, position of the bodies | The radar simulator will be part of a **global scenario simulator**, which will give it the position of every object; the radar works in the **ship frame** and does not compute where the objects are. Nothing is taken from the prototype (`RADARv5/SIMULATOR/10-BLEEDING EDGE`, a proof of concept a year behind on the RF). |
| Q2a, brightness temperatures | (c) A table per type and per band in the file, which the scenario may override. |
| Q2b, galactic background | (a) Galactic frame given by the scenario (pole and centre), profile in latitude and longitude; a constant worst case without a frame. |
| Q3, T_sys of a sector | No fixed exclusion cone: pointings **blinded** beyond a threshold of rise; budget at the **(1 − `short_tol`) quantile** of the other pointings (the rule of the single worst point would have imposed the fringe of the Sun, nearly 10 dB, on the whole sector). |
| Q4, S harmonic in the Ku band | A complete isolation matrix, with the harmonic. |
| Values | "Take the optimistic values every time": the optimistic end of each range, also for subject B already validated. |

Variables (all validated):

| Topic | Decision |
|---|---|
| A1 cold sky | S 3.2 K, Ku 2.8 K. |
| A2 galactic background | 0.5 / 2 / 8 K at 2.8 GHz, σ_b 3°, σ_l 30°, index 2.5. |
| A3 brightness temperatures | Table of `[sky.tb_k]`. |
| A4 pattern for the noise | Element in cos θ, nothing toward the back; random errors not modelled. The main lobe is the real pattern averaged in azimuth (more exact than the Gaussian lobe proposed, pointed out to the user). |
| A5 blinding, evaluation | 10 dB; step 0.5 HPBW_TX; worst point (quantile); the same rule in Ku. |
| A6 ship structure | The thermal noise of the structure is treated at step 2.5 with the masking. |
| B1 digitisation | Baseband I/Q, fs = 1.25 × instantaneous bandwidth. |
| B2 converter | 13 bits, +10 dBm; derived noise figure (20 dB; the value of 8 dB announced during the questions was an error, see §7 n). |
| B3 clipping margin | 3 dB. |
| B4 compression | LNA +10 / +5 dBm (S / Ku), chain after the LNA +15 dBm. |
| B5 limiter | 50 / 25 ns. |
| B6 gain | Fixed; an attenuator to evaluate at 3.3; minimum unsaturated range per sector, alert of the tracking brackets. |
| C isolation | Couplings 90 / 120 dB between faces, −30 dB inside a TRSA, harmonic −45 dBc, filter 80 dB, rejections 80 / 80 dB, margins 6 / 6 dB. |
| C interface mode | **Synchronisation** for now; active cancellation to be reviewed at step 4.3. Before deciding, the user asked how multi-face radars do it (SPY-1: one common transmitter, one face at a time; SPY-6 and Sea Fire 500: nothing public), the costs of active cancellation and a rough estimate of the cost of synchronisation. |
| E1 recombination of the channels | GLRT on the unknown polarisation, computed loss. |
| E2 tracking | 0.05 dB. |
| E3-E4 | `pol_loss_dual_db` removed, `pol_loss_single_db` kept; imbalance of the channels for 3.3; Faraday rotation with no cost in detection; diversity at 2.4; number of converters for 4.4. |

Effect on the test missions (test values only):
- cold T_sys S 154.3 → 144.5 K, Ku 238.7 → 230.8 K; polarisation loss from 0.5 dB to 0.06 dB on WF-LRS: ranges of
  WF-LRS +4.28 % (ST 6 890 → 7 185 km);
- missions without a galactic frame: worst-case galactic background (+7.5 K in S, budget T_sys 152.1 K); ranges +0.1
  to +2.4 %, energy per face −0.6 to −1.1 %, S time 0 to −11 %, Ku time 0 to −9 %; a waveform of CONE_D1-D4 moves from
  coherent to noncoherent (the GLRT loss is lower in noncoherent integration);
- new test mission `mission_sky_demo.json` (Sun, Moon, limb of the Earth, galactic frame): about 1 % of the pointings
  of the SUN sector blinded and budget T_sys +4.7 dB (the fringe of the Sun exceeds 1 % of a small sector), EARTH
  +2.5 dB, MOON +0.3 dB;
- every test mission: rules for the scheduler (synchronisation per band; the 75 MHz S signal at 2.8 GHz puts its
  harmonic on the 14.0 GHz Ku channel).

### Step 2.1: parametric waveforms (21 October 2026)

Framing questions (all accepted):

| Question | Decision |
|---|---|
| Q1, multiplexing of the multibeam | Moved to step 3.1, with the whole multibeam. |
| Q2, speed and migration | Step 2.1: loss of a filter matched to another speed; step 2.2: velocity bank and migration between pulses. |
| Q3, blind range | New sector key `range_min_km`. The user also asks that **in the end the views show only the useful volume**, without the blind zone (step 5.5). |
| Q4, eclipsing | That of the train of the look alone here; the full timeline at step 4.3. |
| Q5, lump `DSP` loss | Broken down: computed weighting, straddle of 0.7 dB kept until 2.2, finite precision 0.3 dB. |
| Q6, bands > 75 MHz | Model valid up to 200 MHz; search space opened at step 3.1. |

Variables (all validated, optimistic end):

| Topic | Decision |
|---|---|
| A1-A3 | LFM and NLFM; NLFM if f_d,max / B ≤ 2 %, otherwise LFM; phase codes excluded. |
| A4-A6 | Range sidelobes = the option of the volume; Taylor n̄ = 5 on reception for LFM; NLFM 0.1 dB. |
| A7 | Physical resolution (widening included). |
| A8-A10 | k_r derived; LFM Doppler loss derived; coupling bias corrected by the Doppler measurement, given as an output. |
| B1-B6 | Exact law of the speed loss (quadratic phase); no loss in the budget before step 2.2; AM/PM 2°/dB, residual after correction, as an output. |
| C1-C8 | `range_min_km` (default 10 % of the range); strict blind zone; PRI ≥ 2R/c + τ + recovery; ambiguous trains staggered over 3 PRIs at ±10 % with the mean eclipsing loss; Doppler ambiguity as an output; eclipsing of the timeline at step 4.3. |
| D1-D3 | Model valid up to 200 MHz; search space unchanged; resolution not held flagged. |

**Correction pointed out to the user.** During the questions, the widening of the weighting had been announced as
×1.13 / ×1.20 / ×1.27 (too coarse a calculation) and, as a consequence, 2 m of resolution at "85 MHz" and 2.27 m at
75 MHz. The right values, computed by `range_weighting`, are ×1.18 / ×1.27 / ×1.34, 89 MHz and 2.37 m. The losses
(0.41 / 0.68 / 0.93 dB) and the k_r were right.

Effect on the test missions (test values only):
- every S look at 75 MHz is NLFM: 0.9 dB of losses less; ranges of WF-LRS +5.3 % (ST 7 185 → 7 567 km);
- energy per face −22 to +6 %, S time −7 to −50 %, Ku time −42 to +53 % (eclipsing of the ambiguous Ku trains against
  lower losses);
- short sectors lose their long pulses; B2_AUTOPROT (20 km) no longer has a waveform: the shortest pulse (20 µs) leaves
  3 km blind, beyond its default shortest range of 2 km (kept: to take up again with the search space of step 3.1);
- every sector that asks for 2 m (the default) is flagged "resolution not held" (2.37 m at 75 MHz).

#### Cumulated gap with the model before the roadmap (the user's request, step 2.1)

Comparison of model V6.0.12 (commit ac4d56e, before step 0.1) and model V6.6.0, with the same waveforms and the same
test missions (`mission_example`, `mission_veille500`, `mission_redundancy_demo`, `mission_synthetic_mix`). **Test
values only: these are neither requirements nor performances of the radar.**

| Quantity | V6.0.12 | V6.6.0 | Gap |
|---|---|---|---|
| T_sys S / Ku | 346.5 / 400 K | 144.5 / 230.8 K (cold sky) | −3.8 / −2.4 dB |
| Pointings per face at 2.8 GHz | 4 167 | 3 016 | −28 % (real beam, wider) |
| Transmit beamwidth at 2.8 GHz | 1.30° | 1.53° | +18 % |
| Losses of WF-LRS, boresight / 45° / 70° | 7.86 / 7.91 / 8.46 dB | 7.00 / 6.74 / 7.86 dB | −0.9 / −1.2 / −0.6 dB |
| Range of WF-LRS on ST, boresight / 45° / 70° | 5 682 / 4 682 / 3 043 km | 7 567 / 6 459 / 4 211 km | **+33 / +38 / +38 %** |
| Range of WF-LRS on KKV, boresight | 613 km | 816 km | +33 % |
| Synthetic Ku tracking on KKV, boresight / 50° | 4 576 / 2 860 km | 6 240 / 4 067 km | **+36 / +42 %** |
| Energy per face to hold the same needs (test missions) | — | — | **−75 to −85 %** |
| S transmit time per face | — | — | −25 to −85 % |
| Ku transmit time per face | — | — | −90 to −99 % |
| Revisit reachable alone (same needs) | — | — | ÷ 4 to ÷ 6.5 |
| Sectors without a playable waveform | 0 | 2 of 21 | A3_HIBAND (2.9 GHz, band edge, step 1.4) and B2_AUTOPROT (blind range, step 2.1) |

For the same resources, an energy divided by 5 is worth a range multiplied by about 1.5 (R ∝ E^¼). The gain comes
mainly from T_sys (review 0.3: an optimised front end instead of a classic T/R module, then the cold sky and the
derived converter at step 1.5: about +3.8 dB in S), from the losses (pre-LNA counted once, ohmic efficiency 1.0,
polarisation by GLRT, NLFM compression), from the real beam (fewer pointings) and from the electrical budget with
2 ms pulses (step 1.3). The pessimistic corrections (active mismatch up to 2.2 dB round trip at 75°, band edges, blind
zone, eclipsing of ambiguous trains, worst-case galactic background, strict checks) take back part of it. The coming
steps will add others (velocity bank and real cells at 2.2, detection criterion at 2.3, targets at 2.4, scheduler and
synchronisation at 4.3).

### Step 2.2: the processing (21 October 2026)

Framing questions (all accepted): Q1 coherence time of the target at step 2.4 (provisional value here); Q2 coherent
blocks then noncoherent integration; Q3 bank of velocity hypotheses; Q4 fixed Pfa per cell, every cell counted; Q5
mean losses (step 2.3 decides); Q6 computed CA-CFAR; Q7 phase noise: loss and Doppler sidelobes.

Variables (all validated, optimistic end):

| Topic | Decision |
|---|---|
| A coherence and oscillator | Photonic spectrum at 10 GHz, one common oscillator, loss 4.34 σ² computed (negligible), Doppler floor as an output, platform 10 µm, provisional target t₀ 0.25 s / p 2, floor removed, blocks of optimal size, SW2/SW4 pulse to pulse. The preliminary calculation showed that the oscillator does not limit the coherence (at most 4e-6 dB even with a realistic space oscillator). |
| B velocity bank | Derived law (intra-pulse + range walk), step at 1 dB, mean loss in the budget, extent of the sector (one hypothesis in tracking), residual 0.1 dB, acceleration at step 2.4, UNCOMPENSATED mode kept. |
| C straddle | Grids ×4 in range and Doppler, no Doppler window, computed losses, `straddle` entry removed. |
| D CFAR | CA-CFAR, 1 024 cells, exact Swerling 1 law, `CFAR` entries removed. |
| E false alarms | Independent resolution cells: range from `range_min_km`, Doppler of one block, velocity hypotheses, angular cells ≈ 0.85; Pfa 1e-8 unchanged. |

Side question of the user: is the number of digital receive beams fixed? No: the number per position is **computed**,
(1.04 HPBW_TX / 0.5 HPBW_RX)², that is 3.38 / 2.95 / 2.64 depending on the option; the number of **simultaneous**
beams depends on the timeline (step 4.3); the capacity of the beamformer is a resource to set at step 4.4 (referral
recorded).

Effect on the test missions (test values only):
- losses of WF-LRS 7.00 → 5.34 dB (straddle, CFAR and migration computed): ranges +10.0 % (ST 7 567 → 8 325 km);
- search energy per face −20 to −36 %, S time −14 to −50 %; most sectors move to single pulses;
- **but** Ku time from −53 % to ×300: the trains need banks of 50 to 535 velocity hypotheses, which multiply the false
  alarms to confirm, and the search optimiser does not see that cost (the user would treat the subject at steps 2.3,
  5.1 and 5.2); several confirmation modes move from KU1+7 to KU7.

### Step 2.3: the detection criterion (21 October 2026)

Framing questions (all accepted): Q1 cumulative Pd over the successive looks; Q2 Pd averaged over the random position
of the target; Q3 T_sys of the sky kept at the quantile; Q4 false-alarm policy with two modes; Q5 exact laws; Q6
lattice step recomputed; Q7 redundancy with the same criterion.

Variables (all validated): A1 `detection.pd` 0.9 as a cumulative Pd at `range_km`; A2 v_close_max; A3 averaged phase;
A4 no ceiling (Pd > 0.001); A5 independent looks; A6 search only; A7 redundancy; B1-B4 offsets of lattice, straddle and
velocity filter, exact laws, a single "positions" loss, 16 quantiles; C1-C5 "fa_rate" mode, 10 false alarms per sector
and per revisit, Pfa 1e-8 in "pfa_cell" mode and for Ku, bounds 1e-14 to 1e-4; D1 spacing 1.4; D2 receive lattice 0.5;
D3 lattice in distribution; D4 setting per sector at step 3.1.

Question of the user: what are the operational consequences of going from 1.04 to 1.4? Gains: 45 % fewer positions and
about 1 dB less energy. Changes: a less uniform coverage from one look to the next (−7.9 dB at the corner), receive beams
per position ×1.8 (instantaneous load, step 4.4). Condition: a radial target stays at the same place in its cell;
decision **(a)**, lattice shifted at every frame (a requirement for the scheduler), rather than (b) a fixed lattice
with a tighter spacing.

Tuning during the coding: a first calculation of the laws was too slow (11 s per curve) and the Swerling 1 quadrature
imprecise (−0.1 dB); they were replaced by a vectorised series and a convolution on the dB grid (exact to 0.01 dB, 20
to 40 ms per curve), then by a direct inversion of the cumulative Pd (13 ms per call of the model).

Effect on the test missions (test values only):
- two regimes according to q = v·RR / R: the long-range sectors (8 000 km, 120 s, 5 km/s: q = 0.075, tens of looks)
  need much less energy, **−69 to −96 %** per face; the anti-KKV sectors (500 km, 20 s, 25 km/s: **q = 1**, the target
  covers the whole required range between two looks) need much more, **+280 to +305 %** on the faces they dominate. The
  former criterion, one look exactly at R, was optimistic for them (the redundancy already gave them a guaranteed range
  of zero, R − v·RR = 0);
- Ku time −80 to −99 % on most faces (10 false alarms per revisit instead of hundreds); several confirmation modes
  change;
- the reference waveform WF-LRS (one look, no sector parameter) loses 10 % of range: a "positions" loss of 4.6 dB with
  the 1.4 lattice at Pd 0.9 on one look.

### Step 2.4: the target models (22 October 2026)

Framing questions (validated): Q1 sector key `target_type`, explicit values as overrides; Q2 frontal RCS per band
(aspect table reserved for tracking); Q3 Swerling case computed from the family and T₀; Q4 T₀ = λ / (2 L ω); Q5
acceleration loss below one cell, bank beyond; Q6 masking levels as outputs and OS-CFAR as an option, the effect on a
dense scene at step 5.4 (moved to phase 6 on 27 October 2026); Q7 depolarisation and diversity; Q8 classes ST, KKV,
SHIP, plus debris and decoys (the user), and the code must accept new types and changes of values in the file alone.

Variables (all validated): A1 schema of a class; A2 `target_type` and overrides; A3 default class, then a dedicated
**GENERIC** (the user: ST stays the reference); A4 frontal co-polar RCS; A5 aspect table reserved; B1 T₀ = k λ / 2Lω,
k = 1; B2 p = 2; B3 continuous fluctuation; B4 alert below 3 T₀; C1-C2 acceleration and bank (1 dB at half a step);
D1-D3 masking, OS-CFAR rank 3/4; E1-E2 cross-polar energy and diversity; F values of the classes.

Decisions of the user during the step:
- SHIP: **frontal** RCS 300 m².
- KKV: the front face is an IR seeker with a **large-diameter mirror** (concept of the GBI kill vehicle). The model adds
  a generic optical component (direct reflection and cat's eye), usable by any class.
- **The classes are means, not absolute values**: the adversary's armament cannot be presupposed, and every value is
  possible. Hence the middle of each range (D 0.3 m, f/D 1, η_r 0.1 as a logarithmic mean), a countermeasure or a decoy
  that imitates the optics described by an override, and the referral to step 5.3 (sensitivity of the verdict to the
  values of the threat).
- Use of the classes recalled: before the step they served only the command-line report and the tests; from now on
  they enter the budget of the missions (a named class, or GENERIC to complete a sector without a class).

Tuning during the coding: the extra computing cost was brought down to about 10 % (stable law cached, table of the
quadratic phase for the acceleration, target of the sector cached).

Effect on the test missions (test values only): see `tests/snapshots/JOURNAL.md`. New test mission
`mission_target_library.json` (sectors KKV, KKV with η_r = 1 as an override, SHIP, DEBRIS, DECOY).

### Step 2.5: the environment (22 October 2026)

Framing questions (validated): Q1 structure as primitives, masking by the aperture tube; Q2 noise of the structure as a
body of the sky; Q3 surface clutter in the budget and converter alert; Q4 noise jammers (stand-off and
self-protection), false echoes at 3.3; Q5 non-threatening objects through a density given by the mission; Q6 Faraday
rotation as an output without a loss; Q7 "background noise" point closed; Q8 GO-CFAR as an option.

Variables (all validated): A1-A3 geometry of the drawing (hull, telescopes, fins, turrets, masts, rails, wings in four
tiers), A4 tube and threshold of 3 dB per pass, no folding; **the code must allow the geometry to be changed** (file
alone); 3D view built on the same primitives; B1-B5 materials (hull 0.01 / 290 K, radiators 0.05 / **750 K**, the
median of a nuclear-powered ship), reflections not counted; C1-C6 surfaces (mask, clutter through the sidelobes and
ambiguous trains, γ Earth −12 / −10 dB and Moon −11.5 dB, Doppler rejection when the scenario allows it, converter
alert); D1-D6 jammers (library of classes as means, nulling 40 dB × 8, burn-through range, median values proposed and
validated); E objects (`objects_per_rr`); F Faraday (`tec_tecu`, `b_parallel_nt`); G GO-CFAR and limb alert.

Explanation asked by the user: the GO-CFAR (half windows, greatest mean, holding the Pfa at clutter edges, loss of
0.05 dB with 1 024 cells, more masking by neighbouring targets).

Findings: no pointing masked by the structure, radiators never seen; on the environment test mission, limiting clutter
near the terrestrial ring, stand-off jammers blinding a few pointings despite the nulling, and a burn-through range of
SPJ_KKV of 11 km with the chosen waveform (114 km at best) against 500 km required.

Measure of performance during the coding: the extra cost of the step is negligible (70.6 s against 70.4 s on
`mission_example`); the same mission took 19.6 s in the morning on the same laptop, also on battery: the machine was
about 3.5 times slower in the afternoon (setting "Legion Balance", 37 %), for an unidentified cause; the machine, not
the code, had lengthened the test suite of step 2.4 (§1.5).

Tuning: when the GO-CFAR was added, the cache of `masking_levels_db` (step 2.4) had come off its function, which made
every `solve()` 100 times slower (a cost table of several hours); corrected before the refreeze. On mains power the cost
table is rebuilt in 1 min 36 and the impact report in 2 min 39.

Effect on the test missions (test values only): only `mission_sky_demo` / EARTH really changes (the Earth seen from a
low orbit: clutter of the iso-range ring, budget T_sys 255 → 998 K, 19.8 % of the pointings limited by the clutter,
energy of faces 3 and 4 +160 to +170 %); see `tests/snapshots/JOURNAL.md`.

New test mission `mission_environment.json` (Earth, Moon, two stand-off jammers, a KKV with SPJ_KKV, objects and
Faraday rotation).

### Geometry of the ship: the 3D model (22 October 2026, model V6.10.1, commit 9ea4985)

After the work was resumed on another machine, an audit of the code of steps 2.4 and 2.5 found that the antenna cone
of the primitives (25.6°) did not match the 25° tilt exactly, with no check at load time. Decisions of the user:
- the apertures are indeed tilted by **25°** (confirmed by the designer of the geometry of the ship);
- the low-resolution 3D model `assets/models/LP_NISO.obj` becomes the **reference of every calculation** of masking
  and of the position of the elements;
- the dimensions of the model checked by the user and validated ("go"): length 149.46 m, span 74.68 m, hull diameter
  17.22 m, apertures 5.248 m from the axis (front face of the panels).

Implementation: `[ship.hull]` and `[ship.parts]` removed; exact ray casting on the triangles of the model; materials per
region (region of the radiators confirmed by the user: V); checks at load time of the dimensions and of the four
apertures (on the front face of a panel, normal to `geometry.tilt_deg`), which settles the point of the audit. The test
of a change of tilt now checks that the radar model follows the tilt and that the tool refuses a tilt that no longer
matches the 3D model.

Effect (test values only): findings unchanged (no pointing masked, radiators never seen); blocked cells per face
735 → 621; key figures of the test missions within 0.01 %; no waveform nor confirmation mode changes (see
`tests/snapshots/JOURNAL.md`).

### Step 3.0: frames of the volumes and navigation (22 October 2026, model V6.11.0, commit 22114fd)

Finding of the user: the volumes were defined in the ship frame; if the ship turns, the watched region turns with it,
which makes no operational sense. A step was added before 3.1.

| Question | Decision |
|---|---|
| Q1 frame of the volumes | Chosen per mission among inertial, local orbital and two directions; each sector may stay in the ship frame. |
| Q2 attitude | One per mission in the mission preparation; the envelope and the profile over time in the global simulator (phase 6; the envelope was planned at 5.3, withdrawn on 27 October 2026): the architecture provides for it from 3.0 (a list, a single rotation function, the calculation downstream in the ship frame). |
| Q3 who applies the rotation | The radar (the computer), from the attitude supplied; the simulator remains the source of the attitude and of the positions. |
| Q4 sky | In the same mission frame as the sectors. |
| Q5 regions not centred on the ship | Referred to the global simulator (parallax). |
| Q6 place | A new step 3.0, before 3.1. |
| D1 to D6 architecture | Four layers, truth and knowledge apart (Feuille_de_route.md, step 3.0); the converter and the RF simulation on the simulation side; the computer receives a navigation message; frames ship, inertial, RTN, limb, two directions (the volume tied to a track at 3.3); scope reduced to the computer; sky predicted by the computer, truth by the simulation. |

Question of substance from the user: the chain global simulation → ship frame → radar simulation → detection. Answer:
yes, with the computer reading only the navigation; saying whether a given object is detected belongs to an
object-by-object mode (scheduler 4.3, discrete-event simulation 5.4), without a separate entry in the roadmap (the
user's decision); the simulator will also have to supply the relative velocity, the class and, in time, the attitude
of the target (RCS against aspect).

Variables (every proposal accepted): N1 a list of a single message (`label`, `epoch`, `q_ship_to_icrf`); N2 Hamilton
quaternion, scalar first, ship → ICRF; N3 norm tolerance 1e-3; N4 optional orbit (`central_body`, `r_km`, `v_kms`),
mandatory for RTN and limb; N5 entry in yaw, pitch, roll 3-2-1 relative to the ICRF or the RTN, editable quaternion;
N6 compatibility (without `nav` nor `frame`: as before). R1 to R5 frames (RTN rather than the LVLH of CCSDS; limb: ε
counted from the limb, `limb_alt_km` **0 km by default**, box only; two directions: at least 1° apart); R6 a new sector
of the interface in `inertial`; R7 global scan window in the ship frame; R8 sky in `ship` or `inertial`, alert at 0.5°
against the navigation. T1 to T6 tests and test mission.

Implementation: `core/frames.py` (computer layer); `Sphere._mask` tests the box or cap in the frame of the sector;
`optimizer.run`, the redundancy (the automatic cut combines only boxes of the same frame), the fast estimate and the 3D
views work on the mission turned into the ship frame; interface: a "Navigation" group, the frame of the sector (with
the altitude of the limb and the two directions), a 3D view "ship" or "ICRF" (camera in the ICRF and ICRF axes); CSV
columns; `tool.frames` out of the fingerprint of the derived files.

Tuning: the 90° rotation test revealed a sector matrix applied in the wrong direction (ship ← ICRF instead of
ship → ICRF; the sky was right); corrected. The test mission, with a symmetric attitude (a rotation of 180°), did not
show it.

Effect (test values only): no existing frozen value changes (the missions are in the ship frame); new mission
`mission_frames.json` and its snapshot. The rotation test shows a gap of less than 1 % on the sky budget of a sector
that contains the Moon, due to the sampling of the sky noise by blocks, which is not invariant under rotation (and of
4 % with the Sun, a hot point source): an effect of the raster, not of the physics. It is a limit of the model (budget
of the mission preparation and future attitude envelope), not of an object-by-object simulation that computes T_sys in
the exact direction: corrected by a local refinement around the hot bodies at 3.1 (option 1, validated by the user).

### Step 3.1: S search rebuilt (22 October 2026)

Framing validated: five blocks, in the order A frequency grid, B waveform space, C transmit multibeam, D environment per
waveform (with the refinement of the sky noise coming from step 3.0), E rules of the optimiser. Coding in six passes
with a pause after each (the user's request).

| Block | Decisions (all validated) |
|---|---|
| A | A step of 5 MHz; a grid **derived from the band** (the whole signal inside the band and outside the exclusions), `freq_candidates_ghz` removed; mission key `spectrum_exclusions_ghz` (S, and Ku for 3.2), guard margin 0; a search in two passes (20 MHz then 5 MHz over ±20 MHz), each free fragment keeping one centre; one frequency per sector; agility referred to block B; checked forcing per sector; outputs (frequency, occupied band, centres removed) and a flag beyond half the centres removed. Finding: the optimum is flat in frequency; the grid serves first to avoid jammed or forbidden spectrum. |
| B | Pulses of 5 and 10 µs added (self-protection: shortest range of interest **2 km**, objects of 0.01 to 0.1 m²; τ ≤ 13.3 µs; converter saturation acceptable, unsaturated range 0.5 to 1.3 km over that range) and 1.0, 1.2, 1.5 ms; bands of 100, 150 and 200 MHz, nothing below 10 MHz; numbers of pulses unchanged; modulation rule kept; **frequency agility** for the noncoherent trains (independent draws min(n, ⌊Δf / (c / 2L)⌋ + 1)); PRI unchanged. The test volume B2_AUTOPROT (20 km) is not a real need. |
| C | S transmission only (the digital receiver already forms its beams, a computing cost at 4.4); modes offered: phase-only superposition (losses 0.4 / 0.6 / 0.8 dB at 2 / 4 / 8 beams), aperture partition (2 or 4), time multiplex (2, 4 or 8, no loss); linear superposition and frequency multiplex discarded; `l8_db` and `p` removed; the "no excess energy" reduction by shortening the pulse; PAE law against back-off referred. Finding: with the budget of transmit time and the interleaving, B beams are worth a pulse B times shorter; the real interest lies at 4.3. Ku multibeam recorded for 3.2. |
| D | Clutter per band and per pointing; progressive Doppler rejection; range brought back to the distance of the surface; self-protection jammer in the calculation of the range (exact form); refinement of the sky around hot sources (rise > 0.5 dB, stand-off jammers; within 3 beamwidths); rotation test with the Sun at 1 %. |
| E | Rules `bin_deg`, `max_wf`, `short_tol`, `n_alphas`, `short_penalty` kept; a deterministic secondary criterion; search lattice spacing per sector among 1.3 to 1.6; spacing of the receive beams fixed until 4.4; exact pruning of the dominated candidates; computing budget: `mission_example` ≤ 60 s sequentially, test suite ≤ 3 min in parallel. |

Questions of the user during the blocks: simultaneous receive beams (no ceiling in the model; a physical limit of
about 4 900 per polarisation, the practical limit is the computing, step 4.4); comparison with the 128 beams of a
present S radar (not pursued at the user's request); revision of the panel (supported by the code within the present
family; checks to add at a real revision, open point); widening of the S band (to treat before P2).

**Pass P1 (model V6.11.1)**: derived grid, exclusions, two-pass search, checked forcing, outputs, secondary criterion.
Tuning: the computing time of `mission_example` rose to 91 s with the fine grid, because of the search of the SNR
required for the cumulative Pd (25 880 calls, 508 distinct); an exact cache brought it to 18 s (16 s before P1 with 3
frequencies). The test sector A3_HIBAND forced 2.9 GHz, where no signal fits: it now forces 2.86 GHz (still above the
break at 2.85 GHz). Effect on the test missions: see `tests/snapshots/JOURNAL.md`.

**Widening of the S band (model V6.11.2, the user's option a, W1 to W7 validated)**: usable band 2.60–2.93 GHz, core
band 2.66–2.88 GHz, edge loss 1.0 dB; scan limits, instantaneous bandwidth (200 MHz) and `pae_sat` (0.80, more
optimistic) kept; values only, absorbed by the code (grid of 67 centres). Gain: agility up to 330 MHz minus the band of
the signal (KKV and DEBRIS can be decorrelated), more free centres against jammers; cost: about 30 to 40 % more
computing for the mission preparation, edge loss on the sectors that go to the edges.

**Pass P2 (model V6.11.3)**: pulses of 5 and 10 µs, 1.0, 1.2, 1.5 ms (the complete list goes from 5 µs to 2.0 ms, 13
values); bands of 100, 150, 200 MHz; frequency agility (field `agility_mhz`, occupied band = B + excursion, draws
⌊Δf / (c / 2L)⌋ + 1); exact pruning of the dominated candidates. 4 368 candidates per sector. Effect: most test sectors
take a 5 µs pulse at 100 MHz (default resolution of 2 m; with the "no excess energy" reduction a short pulse costs the
same energy and less time); B2_AUTOPROT finds a waveform; agility is not chosen on the test missions (targets declared
SW1, a coherent single pulse is better).

Computing time after P2: `mission_example` 52 s sequentially (budget 60 s, after exact caches of `walk_loss_db` and
`oscillator_phase_var`); physics tests 3 min 07 in parallel (the 3 min budget of the suite exceeded). P3 would multiply
the candidates by about 2.25. **Decision of the user**: apply before P3 the accelerations X1 (remove before the
calculation the candidates out of the band at the evaluated frequency, exact), X2 (migration loss in closed form, exact
integral), X3 (frequencies of a sector evaluated in parallel, identical results), X5 (lightening of the test suite);
**not X4** (fine pass limited to the winning families: an approximation). The time budget is to be restated in normal
use of the tool, parallelism included.

**Computing time (model V6.11.4, decision of the user: X1, X2, X3, X5, not X4)**: the 3 min target of the test suite
is **removed**; gains are sought without a target value, and **the precision of the model must never be reduced to
save time** (the user's rule at that date; relaxed on 25 October 2026). Implemented: X1 only the candidates whose
occupied band fits at the evaluated frequency are computed; X2 migration loss in closed form through the sine integral
(gap with the former mean over 401 points < 2·10⁻⁵ dB); X3 frequencies of a sector evaluated in parallel from the main
process (identical results; disabled in the sector processes, under pytest-xdist and by `RADAR_FREQ_PARALLEL=0`); X5
the `runs` fixture of the tests reads the frozen outputs instead of recomputing the missions (the snapshot tests
already recompute them). `mission_example`: 52 → 47 s sequentially, 42 s with X3; test suite: 7 min 06 → about
4 min 30.

**Pass P3 (model V6.11.5), S transmit multibeam**: questions of implementation, all settled by the user. Q1 time
multiplex modelled but removed from the space of the optimiser (same energy and time per position as one beam, never
better: an exact removal); assumptions validated: blind range c·B·τ/2, TRM buffer, duty cycle and PAE on B·τ. Q2 (b)
lattice of the positions of a partition on the widened beam of the sub-aperture. Q3 both cuts of the halves
(horizontal, vertical) evaluated; on the present octagon they are the same beam turned by 90°, so only one is searched
(exact check `partition_cuts`). Q4 losses of the full pulse kept when it is shortened (prudent). Q5 (a) floor of the
shortened pulse τ ≥ 1/B; PAE of the shortened pulse computed exactly.

Exact accelerations of P3 (rule: no loss of precision): range of a superposition derived from its one-beam twin by the
radar equation ((1 / (B · L))^¼, gap with `solve()` < 1e-12); the part of the position-loss law independent of the
velocity bank cached apart (the previous cache saturated with the sub-apertures); Pfa computed once per train of
pulses; pruning that groups the candidates by cost function, the floor compared.

Effect on the test missions (test values only): S transmit time −13 to −99 % per face, energy 0 to +3.8 % (lower PAE of
the shortened pulse); the partition is chosen on the short-range test sectors (it spreads the fixed cost of a pulse,
edge time and floor 1/B, over 3.7 or 13.7 positions); the superposition is never chosen; see
`tests/snapshots/JOURNAL.md`. Referrals: clutter seen by the widened beam of a partition (P4); receive beams per
position ×1.85 / ×3.43 in partition (4.4); interest of the multibeam in the timeline (4.3).

**Questions of P4 (23 October 2026; every recommendation validated, Taylor −30 / −40 dB, guard 10 km)**: Q1 "per band"
means per signal bandwidth B of the S candidates, Ku at 3.2 (yes); Q2 clutter per candidate and per 1° bin, at the
(1 − `short_tol`) quantile of the pointings of the bin, range × (1 − x)^¼, exact grouping of the candidates (yes); Q3
clutter seen by the 2D pattern of the sub-aperture of a partition, far profile to compute (yes); Q4 Gaussian clutter
spectrum centred on `closing_mps`, `closing_spread_mps` = 1 σ (yes; otherwise uniform over the half width); Q5 Taylor
Doppler weighting as an option chosen by the optimiser where there is clutter, levels −30 / −40 dB to confirm (yes);
Q6 floor of the rejection = Doppler floor of the oscillator and motion of the platform (yes); Q7 rejection averaged over
the span of speeds in the averaged Pd (recommended) or at the worst point; Q8 no rejection without coherent integration
(yes); Q9 requirement brought back to d − guard, guard = max(resolution, `surface_guard_km`), default 10 km to confirm;
Q10 cumulative criterion with the reduced R, output of the pointings concerned (yes); Q11 self-protection jammer in
`solve()`, S = SNR_req (N + J), quadratic in 1/R² (yes); Q12 barrage jammer with a fixed density per MHz (yes;
repeater and DRFM at 3.3); Q13 no nulling in the main lobe, the CFAR follows the level (yes).

**Pass P4 (model V6.11.6), environment per waveform**: three implementation choices submitted to the user and
validated: R1 (b1) exact mean of the Pd over the speeds of the target (vectorised bisection, identical inputs solved
once); R2 (c2) classes of requirement rounded up on 5 % of the range, cumulative criterion recomputed per class; R3
blinding of only the pointings that no candidate can clear. Findings: on E_KKV_SPJ (test mission), no candidate reaches
500 km with the jammer in the range (104 km at best); the rule of the plan then took the cheapest of candidates that
were all short (about 1 km). **R4 (b), decision of the user**: when no candidate reaches the range on a segment, the
fewest positions short, then the longest range reached (worst point of the segment relative to its requirement), then
the cost; E_KKV_SPJ moves to 68–79 km (a coherent train of 32 pulses of 200 µs), still flagged; played at full power
on its 582 positions, it takes face 2 from 0.5 % to 124 % of its energy (estimated revisit 20 → 24.9 s): R4 favours
the range even when the gain is expensive (point raised with the user). **Concept of the user (23 October 2026)**:
against a self-protection jammer the S search does not have to burn through; it identifies the jamming axis and the
scheduler points a targeted Ku burn-through search along that axis (Ku gain about 25 times, burn-through range about 5
times for the same energy); referral written at step 4.3 of `Feuille_de_route.md`. **R5 (b), decision of the user**:
on a sector where the self-protection jammer puts the requirement out of reach of the search (more populated bins out
of reach than with the noise alone), the sector is planned against the noise alone, at the normal cost, and flagged
"requirement out of reach of the search, jamming axis given to the scheduler for a Ku burn-through"; R4 (b) remains the
rule of the other shortfalls of range. E_KKV_SPJ returns to 20 / 50 µs (511 to 542 km against the noise), face 2 at
its cost before P4. A defect found at the refreeze: in a long process the S surface data could be lost when the cache
of the sky summaries was emptied (the clutter then ignored for the sector); corrected, with a non-regression test. On
E_EARTH the 5 % grid (1 050 km) brings the reduced requirement back to the required range: D3 changes nothing there.
Time: `mission_environment` 1 min 42 sequentially on the laptop after the exact accelerations (2 min 47 before).

**Pass P5 (model V6.11.7), sky and lattice spacing**: S1 to S4 (cells evaluated one by one where the rise of the block
exceeds 0.5 dB and within 3 beamwidths of a stand-off jammer, of the centre of a small body or of the limb of a large
one); E7 a (search lattice spacing per sector, exact search from 1.3 to 2.0 in steps of 0.1). The rotation test of the
Sun (D7, 1 %) was not held after S1 to S4: on this machine 1.05 % and 1.41 % at the angles of the test, up to 3.9 % and
2.7 % over ten angles from 0.05° to 2.9° (the 2.9 % and 2.0 % noted before came from another measurement, not found
again). Decision of the user (23 October 2026):

| Question | Decision |
|---|---|
| Cost of the precision | The calculation runs in mission preparation only: its cost in memory and time does not weigh on the radar computer; referral to steps 4.3, 4.4 and 5.2 for what would be recomputed in flight. |
| D7 | Option 3 (against a finer raster or a 3 % criterion): cells split into sub-points. |
| Cells split | First the cells at the edge of the blinded region; the measurement showed that this settles the blinded share (0.40 % at most) but not the budget (3.8 %), whose quantile falls in the hot ring where each cell has a single value; **every refined cell** is therefore split (budget 0.15 and 0.81 % at the angles of the test). |
| Points per side | 8 (`tool.sky.refine_subsamples`, with a new meaning: points counted separately, no longer averaged). |
| Criterion | 1 %, unchanged, held; main contributor counted per blinded sub-point. |
| Drift at large angles | A separate test without a criterion, open point (o), at step 5.6. |

Measured cost: the evaluation of the sky of the test sector goes from 0.02 to 0.09 s per frequency. The masking by the
structure, the blinding by the clutter and the absence of a volume in front of a surface stay per whole cell.

### Step 3.2: Ku confirmation rebuilt (23 to 25 October 2026, model V6.13.0)

Framing validated: five blocks, A Ku frequency, B space of the Ku looks, C Ku multibeam, D hand-over S → Ku and roles,
E environment and target in Ku. Rule of the evening: the extra computing cost of each block is estimated before coding,
and no test runs without the user's agreement.

| Block A (all validated) | Decision |
|---|---|
| A1 granularity | one Ku frequency per sector |
| A2 grid | derived from the Ku band: 13.5 GHz + k × 10 MHz, the whole signal inside the band and outside the exclusions |
| A3 fifth harmonic of the S transmissions of the same face | not a frequency rule (it would empty the band: 2.8 GHz ± 50 MHz gives 13.75–14.25 GHz); overlap flagged per sector with the share of the channel covered; the constraint remains the time rule of step 4.3 |
| A4 criterion | for each frequency, the best confirmation mode and the tracking; the pair that minimises the most loaded face is kept (the present criterion of the modes); on a tie, the frequency nearest the centre of the core band |
| A5 candidates | valid centres every 50 MHz, plus the most central centre of each free fragment (about 20), without a fine pass (flat optimum in frequency); extra cost estimated at about +40 % |
| A6 exclusions | `spectrum_exclusions_ghz["Ku"]`, the same rules as in S |
| A7 forcing | sector key `ku_freq_ghz_candidates`, checked; `confirmation.ku_freq_ghz` removed |
| A8 above 14.25 GHz | nothing special: the Ku coverage already enters the admissibility of the modes |

| Block B (all validated) | Decision |
|---|---|
| B1 pulses | add 5 µs, 800 µs, 1.5 ms and τ_max (2.08 ms, derived from the buffer) to 10–400 µs |
| B2 number of pulses | unchanged (1 to 64) |
| B3 PRI | add 5 ms (0.5, 1, 2, 5 ms) |
| B4 bands | 25, 50, 100, 200 MHz |
| B5 look too strong | as in S: pulse shortened at saturated PAs (τ' = s τ, floor τB ≥ 1, exact PAE), instead of lowering the power |
| B6 margin of the confirmation tables | continuous, by bisection down to `p_min` (0.01 dB), instead of the 0.5 dB grid |
| B7 agility | the S rule for the noncoherent trains of n ≥ 2 |
| B8 modulation | the S rule |
| Cost | exact pruning of the dominated candidates (P1); no ordering frequency then looks (P2, not exact). Extra cost estimated at +40 to +60 % per mission. **Clarification of the user**: the computing time in mission preparation is not the variable around which the development is organised (one or two missions a day at most); the trouble with long tests comes from their frequency, not from the time of one mission. |

| Block C (all validated) | Decision |
|---|---|
| C1 modes of the Ku cluster | phase-only superposition and partition; time multiplex modelled, out of the choice until 4.3 |
| C2 cluster of 7 in superposition | a 7-beam entry added to `[multibeam]`, interpolated in log₂ between 4 and 8: 0.76 dB, status D |
| C3 partition in Ku | Ku sub-apertures computed as in S from the composition of the Ku face (to check or add in the code) |
| C4 loss table | a single table for S and Ku |
| C5 latency | an output only: round trips of each mode published per sector for 4.3 |
| C6 tracks close in angle | referred to 4.3 |
| C7 first step of KU1+7 | unchanged, one beam |

| Block D (all validated) | Decision |
|---|---|
| D1 S2 touch | a real S waveform of role `CONFIRM` (`CONFIRM` added to the roles allowed in S, status D): the search waveform of the sector, pointed, with the margin of the table |
| D2 roles | `PROMOTE` removed; `TWS` kept, reserved for track-while-scan (3.3) |
| D3 S/Ku bias | unchanged, 1.1 mrad per axis (V) |
| D4 calibration | referred to 3.4 |
| D5 velocity bank of the Ku confirmation | unchanged (the whole span); narrowing on the speed measured by the search referred to 3.3 |
| D6 confirmation tables | at the Ku frequency of the sector |
| D7 false alarms | unchanged, mean (R/R_det)⁴ of 0.2 (V) |

| Block E (all validated) | Decision |
|---|---|
| E1 self-protection jammer | counted in every Ku look (the exact form of the S, Ku density of the class); alert if none holds |
| E2 Ku burn-through search | computed here (best Ku look pointed along the jamming axis, burn-through range, cost); triggering and timeline at 4.3 |
| E3 Ku clutter | the P4 model per look (code generalised outside the columns of the S search) |
| E4 confirmation tables | the real fluctuation law of the target (Gamma shape, diversity) |
| E5 Ku integration | coherent and noncoherent offered, the optimiser chooses |
| E6 Ku sky | at the Ku frequency of the sector, with the refinement of P5 |

Estimated cost (information): a complete mission about 1.5 to 2.5 times longer than at the end of 3.1.

Coding proposed in passes: Q1 Ku frequency (A, D6); Q2 space of the looks (B); Q3 Ku multibeam (C); Q4 S2 touch and
roles, fluctuation law, integration (D1, D2, E4, E5); Q5 jammer, burn-through and Ku clutter (E1 to E3, E6); Q6 impact
report, frozen values and documentation, at the N3 chosen by the user. Between the passes, only the new or touched
tests, with agreement.

**Passes Q1 to Q5 coded (model V6.12.0, 23 October 2026, not tested at the time of writing)**: `core/tracking.py`
rebuilt. Ku frequency per sector (10 MHz grid derived from the band, centres every 50 MHz and the centre of each free
fragment, pair (frequency, mode) chosen on the most loaded face of the mission, on a tie the nearest to the centre of
the core band); Ku exclusions copied into each sector (`ku_spectrum_exclusions_ghz`); forcing `ku_freq_ghz_candidates`
checked at the validation of the mission. Ku space: `[tool.confirmation]` (pulses 5 µs to τ_max, PRI 0.5 to 5 ms,
bands 25 to 200 MHz, both integrations, agile variant of the noncoherent trains); range at the angle θ = range at 0 ×
h(f, θ), common to every waveform (checked at run time); sky as T^-1/4; self-protection jammer through the exact form;
pulse shortened at saturated PAs (`PositionCosts` made independent of the band). Continuous margins (`margin_db_tol`
0.01 dB; S2 touch on the former 0.5 dB grid (`s2_touch_step_db`), its Ku margin by bisection). Cluster: sequential,
superposition (0.76 dB by interpolation in log₂, the table of the search not modified) or Ku partition (halves,
quarters); the cheapest is kept; round trips published. Confirmation tables with the Gamma law of the target in each
band (the exact laws of `core/detection.py`). Ku clutter per look (P4 model: ratio at the quantile of the group,
Doppler rejection, gain that restores the Pd), taken out of the Ku T_sys budget. Ku burn-through search published for
a sector out of reach under jamming. Roles: `CONFIRM` allowed in S, `PROMOTE` removed. Faraday rotation of the Ku at
the centre of the core band (the Ku frequency is chosen after the search plan).

**Tests of Q1 to Q5 (24 October 2026)**: self-test passed; the new tests of 3.2 passed after two corrections (quantiles
of the detected SNR at k = 1, vectorised S2 margin, grid of the touch brought back to 0.5 dB); full physics suite: 171
passed, 1 expected failure (`test_cost_table_matches_the_parameter_file`, cost table not rebuilt), about 21 min in
parallel (3 606 s cumulated). Snapshot tests not run: they fail by construction until Q6 is done. The computing time
of the missions grew by ×1.5 to ×4.9 (`test_parallel_run_equals_sequential` 229 → 1 115 s), beyond the estimate. An
intermediate commit of Q1 to Q5 validated by the user (frozen values and cost table not rebuilt).

**Resume: Q6**, in the validated order: (a) profile a mission and look for **exact** accelerations (no approximation
without agreement); then the cost table rebuilt, impact report, frozen values refrozen (`JOURNAL.md`), documentation
(history, roadmap, `design/radar_design.tex`), at the N3 chosen by the user; before that N3, make the snapshot tests
less costly (frequency parallelism under pytest).

**Profiling (Q6 a, 24 October 2026, the session stopped here)**: `mission_example` fully sequential under cProfile
(`RADAR_FREQ_PARALLEL=0`, `optimizer.run(mission, workers=1)`, the script inside an `if __name__ == "__main__"` under
Windows), 533 s profiled (the profiler inflates Python code that is called often).

| Part | Time | What costs |
|---|---|---|
| S search (3 sectors, 57 frequencies × 8 spacings = 456 plans) | 361 s (68 %) | `rm.solve` called 985 000 times (about 2 160 waveforms per plan, at θ = 0): 315 s, of which 117 s of inversion of the laws (`detection.required_snr_db`, 105 000 new laws) and about 200 s of losses, blocks, fluctuation, banks and diagnostics (`pulse`, `frame`, Pd per look) of which the optimiser keeps only 5 numbers |
| Ku budget (57 pairs sector × frequency) | 172 s (32 %) | S2 margin (`tracking.ConfirmStats.s2_vec`) 99 s: `pd_single` 74 s (of which 70 s of `np.interp` on large arrays), gains of the 7 beams (`_tx_gain`) 23 s recomputed at every bisection step; spaces of Ku looks (`_LookSpace`) 52 s |

Exact accelerations proposed, **all kept by the user on 25 October 2026 and coded (model V6.12.1)**:

| | Proposal | Exactness | Estimated gain (profiled time) |
|---|---|---|---|
| E1 | `solve` in two parts: one common to the 8 lattice spacings, computed once per (waveform, frequency) (coherent blocks, fluctuation, banks, fixed losses, gains), and one specific to the spacing and the Pfa (position losses, required SNR, CFAR, polarisation); a path of the optimiser without diagnostics; `solve` remains the reference and shares the same code | bit-identical (same operations, same order of summation), equality test against `solve` | −120 to −160 s (S search), −30 s (Ku spaces) |
| E2 | `s2_vec`: gains of the beams kept per touch grid (independent of the Ku margin) | bit-identical | −22 s |
| E3 | `pd_single`: interpolation by index on the regular SNR grid (as `optimizer._pd_at`) instead of `np.interp` | rounding differences (~1e-16), the class of A2 | −40 to −50 s |
| E4 | Ku budget: Ku frequencies of a sector in parallel processes (as the S search) | identical | real time of the Ku budget divided by 3 to 6 |

Discarded: accelerating the inversion of the laws (117 s) would need another root search, which changes the result at
the tolerance (1e-4 dB). Total expected: about −250 s profiled out of 533 (−40 to −50 % per mission), plus E4.
Verification proposed after the coding, with agreement: equality test of E1 / E2 (< 1 min), then a new profiling
(~6 min). Question of the user before the choice (25 October 2026): are the calculations, notably at the limb of the
bodies, valid for one orientation of the ship only? Answer: yes, a single navigation message per mission (attitude,
date, orbit); the positions of the bodies on the faces, the blinding, the refinement, the clutter and the place of the
sectors not tied to the ship depend on it; the rotation test (D7) validates the calculation, not the behaviour of the
mission when the attitude changes. Decision: **the order is kept** (attitude envelope at 5.3, profile over time at 4.3
and 5.4; the envelope moved to phase 6 on 27 October 2026).

Coding (V6.12.1): E1 `radar_model.solve_base` + `solve_look` (the losses that depend on the look keep their place in
the dictionary, the total summed in the same order), `solve` = both + diagnostics, the optimiser keeps `solve_base` in
a cache (`tool.optimizer.solve_base_cache_size` = 16 384, about 2 kB per entry); E2 gains of the beams kept per touch
grid in `s2_vec`; E3 `tracking._interp_grid` (index on the regular SNR grid, flat beyond the ends); E4 Ku budget of
each pair (sector, Ku frequency) in parallel processes (`tracking._ku_freq_task`, the same conditions as the S search).
Three tests added (bit equality of E1 against `solve`, of E2 against the direct calculation, E3 within 1e-12 of
`np.interp`).

**Tests of E1 to E4 (25 October 2026)**: targeted tests passed; comparison with the previous version over 129 024 calls
of `solve` (mission_example) and the S2 margins of the 5 cluster variants: **bit-identical**; profiling 533 s → 329 s
(−38 %), 159 s in parallel. The N3 stopped during the impact report: **the machine (64 GB) ran out of memory**
(processes of the pool kept alive from one mission to the next, unbounded caches).

**Approximations (25 October 2026, the rule of absolute precision removed by the user, model V6.13.0).** A table of
effect and impact was presented (S search 69 % of the calculation, of which inversion of the laws 31 %; Ku budget
31 %). Kept by the user and coded, each one adjustable in `[tool.*]` (the exact value remains available):

| | Approximation | Setting | Effect | Expected gain |
|---|---|---|---|---|
| A1 | Position-loss laws rounded to 0.02 dB. Finding while coding: the Pfa was already on a grid of 1/20 decade; the **position laws** (the part of the velocity filter) made 19 071 laws per sector and frequency | `tool.detection.pos_law_step_db` = 0.02 | required SNR within 0.003 dB at most (measured on 150 laws) | distinct laws ÷ 6 |
| A2 | Tolerance of the inversion of the cumulative criterion 1e-4 → 1e-3 dB | `tool.detection.cum_snr_tol_db` | < 0.001 dB | ~−10 s |
| A4 | Polarisation loss (GLRT) cached per (samples, fluctuation, Pfa) | — | exact | ~−25 s |
| A5 | Frequency searched at the default lattice spacing (1.4), then the 8 spacings at the frequency kept | `tool.optimizer.spacing_after_frequency` = true | small (to measure) | S search ÷ 3 to 4 |
| A6 | Quiet S spectrum (no exclusion nor jammer): 3 centres spread over the core band | `tool.optimizer.freq_quiet_centres` = 3 | small (test: less than 3 % on the objective) | S search ÷ 4 about |
| A8 | Quiet Ku spectrum: 3 Ku centres over the core band | `tool.confirmation.ku_freq_quiet_centres` = 3 | small | Ku budget ÷ 4 to 6 |
| A9 | S2 margins: tolerance 0.05 dB (0.01), 16 quantiles (32), 8 Gauss-Hermite nodes (12) | `tool.confirmation.*` | < 0.05 dB (to measure) | −15 to −20 s |
| T1 | Test bench: output of each case kept with the fingerprint of the code (`tests/.case_cache/`, local); an N3 computes each case once | `RADAR_CASE_CACHE=0` forces the calculation | none | N3 ÷ 2 to 3 |
| T3 | Bounded caches (`tool.detection.snr_cache_size`, `mean_curve_cache_size`, `position_cache_size`); `optimizer.release_memory()` stops the pool and empties the caches after each mission of the bench | — | none | bounded memory |

**N3 of 25 October 2026 (first pass with the progress bar, T1 and T3)**: 18.7 min (more than an hour on 23 October;
`mission_frames` 2.7 min instead of more than 45); 178 tests pass, only the 10 snapshot tests fail (expected: values
of step 3.1, gaps of 3.2 Q1-Q5 and of the approximations, 13 178 values). Measure of the effect on `mission_example`
and `mission_sky_demo` (exact V6.12 against V6.13.0): search energy and time within +0.25 % at most, except EARTH
−5.1 % (three centres find a better frequency than the two-pass search, which was not exhaustive: the frequency matters
for a sector that sees a surface); Ku margins +0.02 to +0.07 dB; 7 to 8 times faster. Mode S2 → KU1+7 in 7 sectors:
measured on `mission_example` with the S2 tolerance put back at 0.01 dB, the mode stays KU1+7; the three modes have the
**same mission load within 1e-4** (0.0119): a tie in fact, broken by tiny differences, not a bias to correct.

Not kept for now: A3 (quantiles 16 → 8), A7 (waveform space reduced then refined), A10 (sky 4 × 4). **Step 3.2 closed
on 25 October 2026**: frozen values refrozen (journal), English reference updated. To review: VEILLE_KV of
mission_veille500 (+9 % of search energy, 2.765 → 2.77 GHz), probably A6: the frequency is not flat for every sector
(options: 5 centres, or a fine pass around the best of the 3).

### Step 3.3: tracking (framing opened on 25 October 2026)

**Purpose**: give the active tracking a physical cost. Until then (3.2), a tracking bracket cost one Ku look per update
at its largest range, SNR = max(detection, accuracy), period `rr_s` imposed, without track dynamics, without
initiation nor track loss, the acceleration assumed known and the prediction error without a pointing loss.
**Inputs**: brackets of the mission (ranges, number of targets, accuracies, period wanted), target class (a_max, speed,
RCS, fluctuation, depolarisation), space of the Ku looks and Ku environment of 3.2, angle accuracy (Cramér-Rao × 1.13),
S/Ku bias. **Outputs**: per bracket, period held or computed, SNR and energy per update and what drives them, prediction
error and pointing loss, cost of the initiation, probability of loss and cost of reacquisition; per face, tracking load
and alerts. **Out of scope**: timeline (4.3), computing (4.4), data association and track-by-track simulation (5.4).

| Framing question | Decision of the user |
|---|---|
| Scope and blocks A (filter and cadence), B (pointing and maintenance), C (initiation), D (targets in the bracket), E (optimistic assumptions: unknown acceleration, range-Doppler coupling, attenuator) | **validated** |
| Block F (polarimetry: discrimination, classification, Faraday, switching e_u / e_v; RCS against aspect; deceptive jamming; volume tied to a track) | **all at 3.3** |
| Update period | **The operator sets a value.** If it is not tenable, the tool gives the computed value as an alert; the operator decides whether it is acceptable or moves other levers (accuracy, number of targets, range and so on) to hold the period wanted. |

**Block A, filter and cadence (validated on 25 October 2026, every proposal)**:

| | Variable | Decision |
|---|---|---|
| A1 | Filter | Steady-state Kalman, 3 states per axis (position, velocity, acceleration), Singer model, Riccati solved numerically |
| A2 | Axes and measurements | 3 decoupled axes: range (measurements of range and of Doppler radial velocity), two cross-range axes (R·θ, angle by Cramér-Rao); measurement accuracies from the SNR of the Ku look |
| A3 | Acceleration | a_max of the class on each of the 3 axes (the divert of a KKV is mostly transverse) |
| A4 | Singer intensity | σ_m² = a_max²/3 (1 + 4 P_max − P₀), P_max = 0, P₀ = 0 (the median, not the worst case) |
| A5 | Time constant τ_m | KKV 5 s, DECOY as the KKV, GENERIC 20 s, SHIP 60 s, DEBRIS / ST without manoeuvre. Finding: DECOY has `accel_max_mps2` = 0 (not propelled), so its τ_m has no effect; a decoy that does not follow the divert of the KKV is a discrimination index (block F) |
| A6 | Floor of the process noise | 0.01 m/s² (relative dynamics poorly modelled) |
| A7 | Meaning of the accuracies | angular zone (σ = zone / 4) on the **predicted** error at the next update; range and radial velocity on the **filtered** error after the update |
| A8 | "Not tenable" | no Ku look of the space holds the accuracies at the operator's period; the alert gives the longest period that holds them, with the cheapest look; the overload of a face stays in the load verdict |

New settings planned: `[targets.<class>].maneuver_tau_s`, `[tracking]` `p_max`, `p0`, `process_noise_floor_mps2`.

**Block B, pointing and maintenance (validated on 25 October 2026, every proposal)**:

| | Variable | Decision |
|---|---|---|
| B1 | Pointing loss | predicted angle error (2 axes) as a position-loss law in the Pd of the Ku look (real Ku beam, method of 2.3) |
| B2 | Predicted error in range | no effect (wide digital window), checked and flagged beyond a threshold |
| B3 | Tracking velocity bank | ±3 σ of the predicted radial velocity (instead of one hypothesis) |
| B4 | Single look or cluster | the cheaper of the two per update (cluster modes of 3.2), without a fixed threshold |
| B5 | Pd per update | `tracking.pd_update` = 0.9 (a mission setting later) |
| B6 | Miss | track extrapolated by one period, next look recomputed with the degraded pointing |
| B7 | Track loss | after N = 3 consecutive misses (`tracking.n_miss_lost`), exact probability by a Markov chain |
| B8 | Cost of a loss | a new detection by the S search (already covered): confirmation (3.2) + initiation (block C) at the rate of loss |
| B9 | Cost per period | expectation over the chain: nominal look + extrapolations + loss |

New settings planned: `tracking.pd_update`, `tracking.n_miss_lost`, `tracking.vel_bank_sigmas`.

**Block C, initiation (validated on 25 October 2026, every proposal)**:

| | Variable | Decision |
|---|---|---|
| C1 | Initial state | position = Ku measurement of the confirmation, radial velocity = Doppler, transverse velocity σ = v_close / 3 (`tracking.init_vel_sigma_frac`), acceleration σ = a_max/√3 |
| C2 | Cadence | at the operator's period from the first look; number of looks computed by iterating the covariance; a stronger pointing loss at the start (B1) |
| C3 | End | accuracies of A7 within 10 % of their steady state (`tracking.init_conv_frac` = 0.1) |
| C4 | Rate | new targets of the sector (`new_targets_per_rr`) + lost tracks (B7), spread per second; since V6.44.0 counted only at the test of the peak (nominal view: no target present) |
| C5 | False tracks | false alarms that pass the Ku confirmation: counted at their rate, flagged beyond a threshold |
| C6 | Start of a track | at the range of the confirmation if a bracket covers it, otherwise at the entry into the farthest bracket (designated by the S search) |

**Block D, targets in the bracket (validated on 25 October 2026)**: D1 cost averaged over 8 ranges of the bracket
(targets uniform in range; number of ranges in `[tool.*]`); D2 period checked at the worst point of the bracket; D3
speed v_close_max of the sector; D4 `n_targets` unchanged (instantaneous population; since V6.44.0 a **peak to
absorb**: no load reserved in the nominal plan, counted at the test of the peak); D5 spread over faces and scan angles
like the search pointings.

**Block E, optimistic assumptions (validated on 25 October 2026)**: E1 acceleration estimated by the filter, a bank of
hypotheses over ±3 σ of the predicted acceleration (`tracking.accel_bank_sigmas`); E2 residual of the range-Doppler
coupling c·τ·σ_fd / (2B) in quadrature in the range measurement (LFM and NLFM); E3 switchable attenuator per look after
the LNA, up to 30 dB in steps of 10 dB (`rx.attenuator_max_db`, `rx.attenuator_step_db` per band), unsaturated range
÷ 10^(A/40); E4 to E6 floors in quadrature: angle 0.05 mrad per axis, range 0.05 m, radial velocity 0.01 m/s
(`tracking.angle_floor_mrad`, `range_floor_m`, `vr_floor_mps`). Remark: these three floors are median values of their
range, not the optimistic end (0.02 mrad, 0.01 m, 0.001 m/s) that the rule of technology values would ask for; pointed
out to the user, who kept the validated values.

**Block F (validated on 25 October 2026, every proposal)**: F1 KKV / decoy discrimination = probability of a correct
discrimination per track and the number of Ku looks needed to reach it, independent indices (depolarisation through
the two channels, statistics of the fluctuation, optical return, manoeuvre seen by the filter), each one a statistical
test whose precision depends on the SNR and the number of looks; F2 `tracking.p_discrimination` = 0.95 (a mission
setting later), alert with the range at which it is reached; F3 the same frame on the pairs of classes: a separability
matrix, an indicator without cost; F4 Faraday: a loss of estimation on the depolarisation index (rotation of 2.5 and
its uncertainty); F5 switching e_u / e_v evaluated as an option of the discrimination looks (0.15 dB of transmit chain
against a full scattering matrix), chosen if cheaper; F6 optional RCS(aspect) table per class, aspect drawn from the
geometry of the approach and an aspect spread of the class, frontal RCS without a table; F7 deceptive jamming: an
indicator of the risk of capture if the self-protection jammer is declared deceptive, the verification counted at the
rate `tracking.deception_verify_rate`; F8 sector frame `track` centred on the predicted direction of a track or a
designation, aperture k σ of the predicted error, updated at every period.

**Coding (V6.14.0, 25 October 2026, passes R1 to R6 launched in one go by the user)**: `core/trackmodel.py` (filter,
requirements, Markov chain, initiation, discrimination), `solve()` (pointing law, Pd of the look, tracking banks,
range-Doppler coupling), tracking budget of `core/tracking.py`, attenuator, aspect table, `track` frame (with the
interface), outputs in the report and the results tab; 12 tests added, one test adapted (the acceleration of a tracking
look is no longer zero by default). Choices and approximations made while coding, **to validate**:
- **Decoupled requirements** (A7): the requirement of filtered range is held by a filter that uses only the range
  measurement, that of radial velocity by a velocity-only filter; the joint filter is better, so this is prudent. It
  allows a single bisection per requirement, independent of the look.
- **Pointing evaluated with the boresight Ku beam (θ = 0)** for every scan bin: prudent (the beam widens with scan), and
  it lets the groups share the spaces of looks.
- **Tracking cluster**: only the hexagonal cluster of 7 beams **in sequence** (cost × 7); the superposition costs 7 L,
  always more; the partition is not offered in tracking.
- **Initiation**: criterion on the **operator's accuracies** × (1 + 0.1), not on the steady-state values (a debris,
  almost without process noise, needed hundreds of looks to approach them); the initiation looks measure at least as well
  as the confirmation (measurement = min(allowed, pass of the confirmation)); cost = number of looks × one look pointed at
  the mean error of the initiation.
- **Reacquisition** after a loss = one initiation + one Ku confirmation look of the main group.
- **Loss chain** for a single look only; the cluster keeps its Pd at the extrapolated updates.
- **Discrimination** made on the tracking looks (no extra energy; the 0.15 dB loss of the polarisation switching is not
  counted in energy, only in the SNR of the indices); decision range = start range − v·n·T, alert below the shortest
  range of interest of the sector.
- **Finding (F3)**: the separability matrix gives P ≈ 1 between every class, because the RCS-level index compares **class
  means without spread**: this is optimistic. Proposal: an RCS spread per class (σ in dB) in the library.
- The fast estimate (`cost_estimate`) keeps the former tracking look (acceleration known, no pointing): recalibration
  referred to 5.5.
- **N3 (25 October 2026, 21 min)**: 190 tests pass; 416 frozen values change (no output of the S search; Ku time ×3 to
  ×3.8 on mission_synthetic_mix, +7 to +9 % on mission_target_library; every period of the test missions is held; 32
  initiation looks for the decoy of mission_target_library); values refrozen (`JOURNAL.md`).

**Full framing (blocks A to F).** Code passes proposed: R1 parameters and track model (A, period alert); R2 pointing,
velocity and acceleration banks, cluster or single look, loss chain (B, E1); R3 initiation, mean over the bracket,
floors, coupling, attenuator (C, D, E2-E6); R4 discrimination, Faraday, polarisation switching, classification
(F1-F5); R5 RCS against aspect, deceptive jamming, `track` frame (F6-F8); R6 impact report, frozen values,
documentation (N3 at the user's choice).

### Step 3.4: ancillary functions (framing opened on 25 October 2026)

**Purpose**: the model assumed a radar that is perfect at all times (every TRM, no calibration time, a lump calibration
residual of 0.5 dB in S and 0.8 dB in Ku). The step accounts for the calibration time and the errors of the TRMs.
**Inputs**: composition of the faces, method / cadence / duration of the calibration, residual errors of the TRMs
(random and correlated per TRSA), drift between two calibrations. **Outputs**: share of the time of the faces taken by
the calibration, gain losses and sidelobe floor derived, consistency checks of the angle floor and of the S/Ku bias.
**Out of scope**: timeline (4.3), supply (4.1), thermal (4.2), priorities (5.1, 5.2).

| Framing question | Decision of the user |
|---|---|
| Scope, blocks A (calibration), B (errors of the TRMs), C (health of the TRMs), D (degraded modes), E (integration) | validated |
| Degraded modes (D) and failures over the mission (C, except the cost of the BIT) | **deferred to the end of the development**: the MVP is a functional model in a **nominal** situation (deferred again to the second version at step 5.7, 19 November 2026) |
| Calibration residual, angle floor, S/Ku bias | **option (c), hybrid**: gain loss and sidelobe floor **derived** from the residual errors (random and correlated per TRSA, at the end of a calibration interval); angle floor and S/Ku bias kept as inputs, with a consistency check and an alert. **The `calibration` residual (0.5 dB S, 0.8 dB Ku) is replaced by the derived value** (the user's decision on a V value). |

**Variables (validated on 25 October 2026, every proposal)**:

| | Variable | Value |
|---|---|---|
| A1 | Method | internal calibration through the couplers of each TRM (transmit and receive loop), all the TRMs of a face at once (orthogonal codes); mutual coupling as a check; S/Ku alignment on external objects referred to 4.3 |
| A2 | Interval `cal_interval_s` | 300 s (S and Ku) |
| A3 | Duration `cal_duration_s` per face | S 10 ms, Ku 50 ms (share of the time 3·10⁻⁵ and 1.7·10⁻⁴) |
| A4 | Energy | neglected |
| A5 | Drift correlated per TRSA | 0.1 °/min, 0.01 dB/min |
| B1 | Random error per TRM | 1°, 0.1 dB (optimistic end; today 2 to 3°, 0.2 to 0.3 dB) |
| B2 | Error correlated per TRSA | 0.5°, 0.05 dB |
<!-- TRANSLATION CURSOR: next part to translate is §11 of Choix_architecturaux.md from the line after "| B2 | Erreur
corrélée par TRSA |" of step 3.4 (line 1881 of the French file on 29 November 2026) onward, in order; the table of the
variables of step 3.4 continues there. Each chunk is appended here, the cursor moved after it, and committed. -->

