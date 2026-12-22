# Radar mission-preparation tool: decision journal

This journal records the decisions that shaped the tool and the radar model: the working method agreed with the user,
the organisation of the software, the operator's mission model, the open points, and the history of every decision,
question by question, with its reasons. It does not describe the model as it stands: that is the role of the single
reference `Documentation/reference/design/radar_design.tex` (and `.pdf`), in which every model section also gives its validity,
its limitations and the tests that verify it. The values of the parameters, with their status, source, readers and
history, are in `Documentation/reference/Parameter_traceability.md`, generated from `radar_system.toml` at every full test
pass. The progress of the work is in `Documentation/project/Roadmap.md`.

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
`Roadmap.md`. Their French text remains in the git history.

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
| Roadmap | Phases 0 to 6, followed step by step from session to session (`Roadmap.md`). |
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
| `Documentation/reference/design/radar_design.tex` and `.pdf` | The single reference of the model, in English: the radar, every model with its equations, assumptions, validity, limitations, verification and code. Kept up to date at the steps that change the model; built with three passes of pdflatex, the auxiliary files outside the repository (on the main PC MiKTeX is installed for the user, `%LOCALAPPDATA%/Programs/MiKTeX/miktex/bin/x64/pdflatex.exe`). |
| `Documentation/reference/Parameter_traceability.md` | Generated at the end of every N3 (`tools/gen_param_trace.py`): every parameter with its value, unit, status, date, source, readers in the code, documentation section and history of its changes. |
| `Documentation/project/Decision_journal.md` (this journal) | The working method, the software architecture, the mission model, the open points and the history of the decisions, question by question. |
| `Documentation/project/Roadmap.md` | The roadmap, the progress and, for each step, the decisions taken and the items referred from other steps. |
| `radar_system.toml` | The values themselves; the `source` field of every entry summarises its justification. |
| Header of `radar/rf/radar_model.py` | The change log of the model (V6.0.0 to V6.53.2) and what each version changed. |
| `tests/snapshots/JOURNAL.md` | Every refreeze of the frozen test values and its causes. |
| Local working memory (outside the repository) | Local to each machine and **not shared**: it is only a shortcut. Everything needed to resume is in the repository (this table, §1.3, §1.5, §1.6); when they differ, the repository is the reference. |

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
3. Check the installation: `python radar/rf/radar_model.py --selftest`, then `python -m pytest -q` from `app/` (everything
   must pass, see §4).
4. Start the tool: `python main.py` from `app/`, or the launcher `Radar Mission Preparation.exe` at the root of the
   repository (`app/Radar Mission Preparation.bat`); the scenario editor has its own launcher.
5. Read `Roadmap.md` (progress table: the next step), §1.5 (pending work) and §1.6 (working knowledge), then
   follow the procedure of a step.

Procedure of a step:
1. Restate the purpose, the inputs and the outputs of the step.
2. Ask the questions variable by variable, grouped by topic, and wait for the decisions.
3. Code: entries in `radar_system.toml` (value, unit, status, source, date), the version of the model and its change
   log at the head of `radar/rf/radar_model.py`, the self-test and `tests/test_physics.py`.
4. Rebuild the table of the fast estimate when it is stale: `python tools/gen_cost_table.py` (the caches of the
   pattern and of the structure rebuild themselves; commit them when they change).
5. Read the impact report, `python tests/impact_report.py` (key figures, waveforms and confirmation modes that change),
   and write it down in `tests/snapshots/JOURNAL.md`.
6. Refreeze the values, `python tests/update_snapshots.py`, on the user's decision, then run the tests of the level
   wanted by `python tests/run_tests.py` (test protocol, §1.3).
7. Update the reference, this journal and `Roadmap.md`, then check by a search that every modified passage is
   present (§1.6).
8. Commit and push on request (§1.3: neutral message, no assistant signature). The hash of the commit of a step is
   reported in the progress table of `Roadmap.md` at the next documentation commit.

### 1.5 Pending work outside the roadmap (updated on 29 November 2026)

| Topic | State | What to do |
|---|---|---|
| Duration of the test suite | Solved. The gap seen on the laptop (up to 3.5 times slower on battery, precise cause not identified) came from the machine, not from the code. Since 22 October 2026 the suite runs in parallel (pytest-xdist); reference durations in §1.6. | To compare two machines, time `mission_example` sequentially (§1.6), on mains power and in performance mode. |
| Commit hashes | 2.4 `008d583`; 2.5 `baeadcf`; 3D geometry V6.10.1 `9ea4985`; 3.0 `22114fd`; parallel tests `146cae9`; 3.1 P1 `90555d8`; wider S band `b4be91e`; 3.1 P2 `cd97216`; computing time X1-X5 `f6a526c`; 3.1 P3 `b0dbc09`; 3.1 P4 `f8fa433`; 3.1 P5 intermediate `d19829e`; then 5.2 P6 `78ba4e1`, 5.2 P7 `db1af20` (refreeze `bb2e170`), 5.3 P1 `37bcd0c`, 5.3 P2 `8565545`, 5.3 P3 `ed15e4a`, 5.3 closed `57ffac7`, 5.4 M1 `94514cb`, M2 `fd028f8`, M3 `e07619c`, chain requirement `fbac987`, returns V6.33.0 and decisions V6.34.0 with refreeze and phase 6 S1, S2, S5 `bc30175`, phase 6 S3a `6f4efce` (the rest in the progress table of `Roadmap.md`). | — |
| Next step | **State on 29 November 2026: step 5.7 closed, RF model frozen at V6.53.2**, snapshots refrozen (`7fcd263`). Step 5.6 closed on 6 December 2026 (frozen reference cases done, `63198e1`; the operator manual moved to step 7.1, at the very end of development, the user's decision): the reference rewritten in English and completed as the model note (`0eb9ec7`), parameter traceability coded (`531bc27`, first collection of the readers at the next real N3). Local work of 14 November 2026 (step 5.7 A3a pumps derived from the flow, A3c expansion of the TRSA gap), superseded on `main` by the deferral to V7 of 19 November, kept for the second version on the branch `v2-thermal-couplings` (`74320b3`, based on `e5ebc74`, pushed), not merged. | **Resume**: finish the English rewrite of the documentation (this journal, then the roadmap, the notes and the other documents), then phase 6 from 6.4 (radar in the loop), framed with the user first; the operator manual at the very end (7.1). |
| Local backups of the history rewrite | On the laptop only: branch `backup-before-rewrite` and `refs/original/`, kept at the user's request; a `git stash` of local cache files (27 October 2026). | Delete them when the user says so; nothing to do on another machine. |
| Files rewritten by the laptop | `cache/radar/rf/structure_cache.npz` (and sometimes `radar/estimate/cost_table.json`) are rewritten by the calculations of the laptop; a refreeze there also rewrites `tests/snapshots/model.json` with noise in the last digit. | On the laptop: do not commit them, restore `model.json` if the "model" case has not changed. On the main PC, point 4 of the procedure applies (commit the caches when they change). |
| Documentation of step 2.4 | Part of the updates of this document (header, modules, count of entries, CFAR and coherence lines) had not been applied in commit `008d583`; caught up with step 2.5. | Check at every step that each replacement in the documentation was actually applied. |
| Local copies outside the repository | `PROJECT_CONTEXT.md`, `README.txt`, `radar_params_restore.md` at the root, excluded by `.git/info/exclude`: older than the roadmap, replaced by `Documentation/`. | Do not commit them; they may be missing on another machine without consequence. |
| Building the executable | Deferred (decision of 19 October 2026): the present layout (`main.py` + `radar/` + `ui/gui/`, launchers that install `requirements.txt` at the first start and run `pythonw`) stays as it is until delivery. At delivery: PyInstaller in one folder (about 400 to 700 MB with VTK and Qt), zipped outside the repository, a script `tools/build_exe.bat`, possible antivirus false positives. | Propose nothing before the user announces the delivery. |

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
- Do not restore `cache/radar/rf/structure_cache.npz` from git during a pass: when the parameter file has changed, every process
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
- Self-protection volume: the last protection against small objects (micrometeorites, RVs, micro-debris) of 0.01 to
  0.1 m²; the shortest range of interest is **2 km**; the saturation of the converters is acceptable if the
  unsaturated range stays of the order of a few km (it is 0.5 to 1.3 km over that range). No real volume has a range
  limited to 20 km (step 3.1, block B).
- Panel: its composition is entirely derived by the code within the present family; the checks of a revised
  composition (fit on the panel of the 3D model, end-to-end test) will be made at a real revision (open point of
  `Roadmap.md`).
- Ku multibeam is a matter of latency, not a lever of the budget; the capacity of the beamformer and the computing
  belong to step 4.4.

---

## 2. Software architecture

### 2.1 Modules

The modules and their roles are listed in the reference (`radar_design`, section *Software*), which is kept up to date
with the code. The principles that do not change are these: `radar/` holds the whole model and has no Qt dependency;
`ui/gui/` holds the PyQt5 interfaces with their 3D views (PyVista); `sim/` holds the global scenario simulator (format,
propagation, attitude, ephemerides, geometry seen from the ship, the single work file); `tools/` holds the command-line
tools (cost table, comparison of the estimate with the exact calculation, robustness test, parameter traceability);
`tests/` holds the test bench (§4).

### 2.2 Derived files and their consistency

| File | Content | Guarantee of consistency |
|---|---|---|
| `radar/estimate/cost_table.json` | Fallback table of the fast estimate: least energy per pointing against range, RCS, speed and angle, at the reference frequency, with the receive sidelobe option used. | Carries the fingerprint of the parameters; a test checks that it is current. To rebuild it: `python tools/gen_cost_table.py`. |
| `cache/radar/rf/structure_cache.npz` | Per face, the blocked fraction and the ε·T of the parts hit on a (u, v) grid, and the directions of the structure seen from the centre of the aperture (step 2.5). | Fingerprint of the geometry (`[ship]`, tilt, azimuths of the faces, `[tool.environment]` settings). Recomputed automatically when it changes (about 20 s), rewritten only for the default parameter file. A test checks that it is current. |
| `cache/radar/rf/antenna_cache.json` | Patterns computed for each band. | Indexed by a hash of all its inputs (build-up, options, n̄, `[tool.pattern]` settings and version of the algorithm). Recomputed automatically when its inputs change (about 8 s), **rewritten only for the default parameter file**: a trial on a modified copy does not touch the cache of the repository. A test checks that it is current. |
| `Documentation/reference/Parameter_traceability.md` | The traceability of the parameters (29 November 2026). | Generated at the end of every complete N3 from the parameter file, the readers recorded and the git history; carries the stamps of the values and statuses, which a fast test compares with the file. |
| Local caches (outside the repository) | Cost profiles, instant profiles, recalibrations, flight plans, time profiles, the cases of the N3 (`tests/.case_cache`), the readers of the parameters (`tests/.param_reads`). | Stamped by the values of the parameter file (`infra.params.values_stamp`) and, for the cases, by the fingerprint of the code; excluded by `.git/info/exclude`. |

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
| Test missions | `mission_example` (in JSON and in CSV), `mission_veille500`, `mission_redundancy_demo`, `mission_synthetic_mix`, `mission_sky_demo` (step 1.5: a sky with the Sun, the Moon, the limb of the Earth and a galactic frame), `mission_target_library` (step 2.4: one sector per target class, plus an overridden RV), `mission_environment` (step 2.5), `mission_frames` (step 3.0: low Earth orbit at 400 km, ship pointed at the nadir, one sector per frame, inertial sky). The first two were recovered from the git history. |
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
| **`compute_saturation`** (5.2 P7) | absent = false | true or false (case "Compute saturation limit" of the mission settings): the saturation table and its critique computed by the exact calculation. **Never by default** since 6 December 2026 (more than an hour on a two-volume mission, the plan never depends on it); a warning when it is ticked. Absent: the verdict keeps its line "saturation at the specification" (from the loads), without the first volume shed. |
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
| `fluctuation`, `depol_db`, `length_m`, `rotation_dps`, `accel_max_mps2`, `optics_diameter_m`, `optics_f_ratio`, `optics_retro_eff` | those of the class | **Step 2.4.** Optional overrides of the values of the class (for example an RV with countermeasures, or a decoy that imitates the optics). |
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
the table "Open points to place in the steps" of `Roadmap.md`, which is the reference. The points listed in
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
  58.5° and 55°, flagged per sector. [V7, with the mechanics, 5.7 B14.]
- **(g)** `rx_taper_edge` = "inscribed" (status D) to confirm. [Confirmed, status V, 5.7 block E.]
- **(h)** Mass of the energy reserves (step 1.3): 122 kJ per face in S and 147 kJ in Ku, about 270 kg per face at
  1 J/g (2050 assumption), about 1.1 t for the four faces; no mass budget is planned. [Dropped, 5.7 B22.]
- **(i)** The 0.5 mm gap assumes materials matched in thermal expansion (step 4.2). [V7, 5.7 B16.]
- **(j)** `mission_detection_envelope.csv`, an obsolete artefact older than the roadmap (model V6.0.12), read by no code
  and with no generating tool: **deleted** on the user's decision (20 October 2026); it remains in the git history.
- **(k)** The mutual coupling at the edges of the tiles and the real pattern of the radiating element are not modelled
  (isotropic elements in the array factor; the sky integral takes an element in cos θ, nothing toward the back, since
  step 1.5). [V7, 5.7 B18.]
- **(l)** The couplings of the isolation (step 1.5: 90 and 120 dB between faces, −30 dB inside a TRSA) are orders of
  magnitude taken at the optimistic end; the faces are in each other's near field (Fraunhofer limit about 325 m in S):
  an electromagnetic simulation would be needed. [V7, 5.7 B19.]
- **(m)** The random amplitude and phase errors of the TRMs are not modelled (about 0.2 % of the power out of the lobe
  for 0.2 dB and 2° rms, negligible against the 2 to 5 % of the weighting for the sky noise). [Dropped, 5.7 B20.]
- **(n)** Correction made at step 1.5: during the questions, the noise figure of the converter had been announced at
  about 8 dB with 13 bits and +10 dBm. This was wrong: it stays at 20 dB, because 6 dB more full scale cost what the
  thirteenth bit brings. The system temperatures announced (144.5 and 230.8 K) were right. [Information.]
- **(o)** Drift of the rotation test of the sun at large angles (step 3.1, P5): the T_sys budget varies by 0.8 % at
  1.13°, 1.3 % at 1.57° and 1.4 % at 2.9° (blinded share below 0.5 %), growing steadily with the angle, which suggests a
  physical effect of the fixed faces. [V7, with the element pattern and the sky integral; placed at the closure of
  5.7.]

---

## 8. History of the decisions

The history is kept as it was written at each date: the values, states and plans it quotes are those of that date, and the references of the form "§5.13" or "§7.15" point to sections of the former French journal (parameters, formulas, roadmap), which remain in the git history of this file. The present state of the model is described by the reference `radar_design`.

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
| Range of WF-LRS on RV, boresight | 613 km | 816 km | +33 % |
| Synthetic Ku tracking on RV, boresight / 50° | 4 576 / 2 860 km | 6 240 / 4 067 km | **+36 / +42 %** |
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
  need much less energy, **−69 to −96 %** per face; the anti-RV sectors (500 km, 20 s, 25 km/s: **q = 1**, the target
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
dense scene at step 5.4 (moved to phase 6 on 27 October 2026); Q7 depolarisation and diversity; Q8 classes ST, RV,
SHIP, plus debris and decoys (the user), and the code must accept new types and changes of values in the file alone.

Variables (all validated): A1 schema of a class; A2 `target_type` and overrides; A3 default class, then a dedicated
**GENERIC** (the user: ST stays the reference); A4 frontal co-polar RCS; A5 aspect table reserved; B1 T₀ = k λ / 2Lω,
k = 1; B2 p = 2; B3 continuous fluctuation; B4 alert below 3 T₀; C1-C2 acceleration and bank (1 dB at half a step);
D1-D3 masking, OS-CFAR rank 3/4; E1-E2 cross-polar energy and diversity; F values of the classes.

Decisions of the user during the step:
- SHIP: **frontal** RCS 300 m².
- RV: the front face is an IR seeker with a **large-diameter mirror** (concept of the GBI kill vehicle). The model adds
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
`mission_target_library.json` (sectors RV, RV with η_r = 1 as an override, SHIP, DEBRIS, DECOY).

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
SPJ_RV of 11 km with the chosen waveform (114 km at best) against 500 km required.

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

New test mission `mission_environment.json` (Earth, Moon, two stand-off jammers, an RV with SPJ_RV, objects and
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
| D1 to D6 architecture | Four layers, truth and knowledge apart (Roadmap.md, step 3.0); the converter and the RF simulation on the simulation side; the computer receives a navigation message; frames ship, inertial, RTN, limb, two directions (the volume tied to a track at 3.3); scope reduced to the computer; sky predicted by the computer, truth by the simulation. |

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

Implementation: `radar/rf/frames.py` (computer layer); `Sphere._mask` tests the box or cap in the frame of the sector;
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
the signal (RV and DEBRIS can be decorrelated), more free centres against jammers; cost: about 30 to 40 % more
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
blinding of only the pointings that no candidate can clear. Findings: on E_RV_SPJ (test mission), no candidate reaches
500 km with the jammer in the range (104 km at best); the rule of the plan then took the cheapest of candidates that
were all short (about 1 km). **R4 (b), decision of the user**: when no candidate reaches the range on a segment, the
fewest positions short, then the longest range reached (worst point of the segment relative to its requirement), then
the cost; E_RV_SPJ moves to 68–79 km (a coherent train of 32 pulses of 200 µs), still flagged; played at full power
on its 582 positions, it takes face 2 from 0.5 % to 124 % of its energy (estimated revisit 20 → 24.9 s): R4 favours
the range even when the gain is expensive (point raised with the user). **Concept of the user (23 October 2026)**:
against a self-protection jammer the S search does not have to burn through; it identifies the jamming axis and the
scheduler points a targeted Ku burn-through search along that axis (Ku gain about 25 times, burn-through range about 5
times for the same energy); referral written at step 4.3 of `Roadmap.md`. **R5 (b), decision of the user**:
on a sector where the self-protection jammer puts the requirement out of reach of the search (more populated bins out
of reach than with the noise alone), the sector is planned against the noise alone, at the normal cost, and flagged
"requirement out of reach of the search, jamming axis given to the scheduler for a Ku burn-through"; R4 (b) remains the
rule of the other shortfalls of range. E_RV_SPJ returns to 20 / 50 µs (511 to 542 km against the noise), face 2 at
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

**Passes Q1 to Q5 coded (model V6.12.0, 23 October 2026, not tested at the time of writing)**: `radar/track/tracking.py`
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
band (the exact laws of `radar/rf/detection.py`). Ku clutter per look (P4 model: ratio at the quantile of the group,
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
| A3 | Acceleration | a_max of the class on each of the 3 axes (the divert of an RV is mostly transverse) |
| A4 | Singer intensity | σ_m² = a_max²/3 (1 + 4 P_max − P₀), P_max = 0, P₀ = 0 (the median, not the worst case) |
| A5 | Time constant τ_m | RV 5 s, DECOY as the RV, GENERIC 20 s, SHIP 60 s, DEBRIS / ST without manoeuvre. Finding: DECOY has `accel_max_mps2` = 0 (not propelled), so its τ_m has no effect; a decoy that does not follow the divert of the RV is a discrimination index (block F) |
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

**Block F (validated on 25 October 2026, every proposal)**: F1 RV / decoy discrimination = probability of a correct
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

**Coding (V6.14.0, 25 October 2026, passes R1 to R6 launched in one go by the user)**: `radar/track/trackmodel.py` (filter,
requirements, Markov chain, initiation, discrimination), `solve()` (pointing law, Pd of the look, tracking banks,
range-Doppler coupling), tracking budget of `radar/track/tracking.py`, attenuator, aspect table, `track` frame (with the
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
| B3 | Phase quantisation | none (digital beamforming, true time delay per TRM) |
| B4 | Derived loss | Ruze (phase e^(−σ²), amplitude 1/(1+σ²)) on the total variance at the end of the interval, transmit and receive: **≈ 0.006 dB** in S as in Ku, instead of 0.5 and 0.8 dB |
| B5 | Average sidelobe floor | σ²/(η N) + σ_c²/(η N_TRSA): **≈ −59 dB**; alert if it exceeds the lowest receive option − 10 dB |
| B6 | Consistency | scan of the correlated errors ≈ 0.015 mrad (S), 0.003 mrad (Ku), below the angle floor of 0.05 mrad; S/Ku bias 1.1 mrad above the combined scan; alert otherwise |
| BIT | Built-in tests | included in the calibration (the coupler loop serves as monitoring), no separate cost |
| E1-E3 | Integration | calibration time taken from the S and Ku transmit time of each face in the mission budget (outputs `calibration_s_time`, `calibration_ku_time`); section `[band.*.errors]` that replaces the `calibration` entry; output `array_errors`; no per-mission setting |

**Coding (V6.15.0, 25 October 2026)**: `radar_model.array_error_loss_db`, `array_errors`, `calibration_checks`; `calibration` loss derived at load time; calibration time and alerts in `tracking.budget`; 2 tests. **N3 (25 October 2026, 20.5 min)**: 190 tests pass; WF-LRS ranges +2.89 %, S energy and time of the faces −7 to −14 %; the Ku calibration time (1.7·10⁻⁴) now dominates the small Ku times of the test missions; four sectors of mission_redundancy_demo drop their longest pulse. The hand-computed test of the self-test still kept 0.5 dB: corrected (Ruze computed from the file). Frozen values refrozen (`JOURNAL.md`).

### Step 4.1: electrical power (framing opened on 25 October 2026)

**Purpose**: today only the average energy over the revisit is checked (`face_elec_mw` × chain 0.917); neither the instantaneous power of a face during a look (≈ 8.2 MW at d = 0.65 against 2 MW allocated), nor the recharge of the TRM buffers during a train, nor the sum of the face allocations against the ship's 8 MW (defect found: only one face is compared with the 8 MW). **Inputs**: allocation per face (mission), always-on consumption per element, continuous capacity of a TRM, storage per face. **Outputs**: per face, always-on consumption, look power, storage needed against available, waveforms removed; sum of the allocations; alerts. **Out of scope**: thermal (4.2), fine timeline (4.3), computer (4.4), optimisation of the distribution (5.2).

| Framing question | Decision of the user |
|---|---|
| Scope, blocks A (distribution of the 8 MW), B (always-on consumption), C (TRM feed), D (instantaneous power and face storage), E (bus transients, output only) | validated |
| Waveform beyond the feed of a TRM | **removed** from the search space |
| Storage check before the scheduler | **both**: per look and on the worst burst of the revisit |

**Variables (validated on 25 October 2026)**:

| | Variable | Decision |
|---|---|---|
| A (revised at the user's question) | Distribution | **common pool**: sum of the average powers drawn by the 4 faces (transmit + always-on, through the chain) ≤ `ship_elec_total_mw` 8 MW; a face may exceed 2 MW if the others consume less; physical ceiling per face `face_feeder_max_mw` = **8 MW**; the mission's `face_elec_mw` becomes an **optional ceiling reserved by the operator** (a number or a list of 4); energy verdict at ship level; the search optimiser keeps a reference of 8 / 4 = 2 MW per face to arbitrate energy and time (joint arbitration in 5.2); outputs: power drawn per face, pool margin, suggested distribution |
| B1 | ADC (250 MS/s, 13 bits) | 0.1 W (today 0.3 to 1 W): S 1.0 kW, Ku 24.5 kW per face |
| B2 | Receive channel per polarisation | S 0.5 W, Ku 0.1 W: S 4.9 kW, Ku 24.5 kW |
| B3 | Beamforming and processing | 50 kW per face (provisional, 4.4) |
| B4 | Control and auxiliaries | 2 kW per face |
| B5 | Cooling pumps | 2 % of the average dissipated heat (4.2) |
| B6 | Receive | always on; total ≈ 107 kW per face + pumps; `overhead_frac` removed |
| C1 | Continuous feed of a TRM | S 1 700 W, Ku 80 W |
| C2 | Buffer recharge during a train | at the continuous capacity between two pulses; waveform **removed** if the net energy drawn over the train plus one pulse exceeds `buffer_max_fraction` of the buffer |
| D1-D3 | Face storage (S + Ku) | 5 MJ, discharge 15 MW, usable depth 80 % |
| D4 | Per-look check | look energy − recharge power × duration ≤ usable storage; power drawn ≤ 15 MW |
| D5 | Burst | transmissions of a revisit assumed contiguous: deficit ≤ usable storage, recharge at the physical ceiling of the face |
| E1 | Transients | output only: power drawn at the start of a look and its slope on the pulse edges |

**Coding (V6.16.0, 25 October 2026)**: `radar_model.non_tx_power_w`, `face_bus_draw_w`, `trm_supply_check` (in `solve_base`: the waveform is removed), `face_elec_avail_w` net of the always-on consumption; `optimizer.run` keeps the 2 MW reference, the mission key becomes a ceiling; `tracking.budget`: bus draw per face, ceiling (face feeder, operator ceiling), ship load and suggested distribution, storage checks per look (worst S search pass of the plan and worst Ku look) and per burst, peak, transients; interface: ceiling per face (0 = shared). Findings while coding:
- **Burst (D5)**: grouping all the transmissions of a revisit (≈ 5 s at ≈ 12 MW for mission_veille500, revisit 120 s) always exhausts the 4 usable MJ (deficit ≈ 24 MJ). The check remains an alert and in addition gives a **scheduler rule**: at most ≈ 0.29 s of contiguous transmission at full power per face, then recharge (4.3). The status of the face does not depend on it.
- No S waveform is removed by the TRM feed; 68 Ku looks out of 2 356 are (long trains with a high duty factor).
- The test missions keep `face_elec_mw` = 2: they run with a 2 MW ceiling per face (behaviour close to the old one); a zero or absent ceiling pools the faces.
- **N3 (25 October 2026, 22.2 min)**: 194 tests pass; 1 361 frozen values change, no S waveform set changes; the energy load of the faces rises (always-on consumption ≈ 5.7 % of a 2 MW ceiling, also visible on idle faces); `test_tracking_loads_add_up` updated (calibration time of 3.4, energy load = bus draw / ceiling); values refrozen (`JOURNAL.md`). English reference enriched: glossary of the quantities and of the physical phenomena, final table of the modelled effects with their impact ranges.

### Step 4.2: thermal (framing opened on 25 October 2026)

**Purpose**: heat is today only an output (≈ 370 W per S TRM at peak at d = 0.65; average heat per face), with no checked removal capacity; the always-on consumption of 4.1 (106.9 kW per face) is not counted in the dissipation; `duty_max` (0.65, D), the PAE slope, the calibration drift and the pumps stand in for thermal limits. **Inputs**: heats (1.3, 4.1), thermal resistances and time constants, maximum temperatures, cooling capacity per face, ship heat rejection reserved for the radar. **Outputs**: junction temperature rise per waveform, total heat and flux per face with margin, cold plate temperature over a burst, ship heat against rejection, alerts and scheduler rules. **Out of scope**: detailed calculation (CFD, finite elements), radiators, timeline (4.3), drift of RF performance with temperature.

| Framing question | Decision of the user |
|---|---|
| Blocks A (complete heat balance), B (GaN junction, transient Z_th), C (microchannel cold plate, inertia, burst), D (ship heat rejection, common to the faces), E (couplings) | validated |
| Waveform beyond the junction temperature | **removed**, but **the impact must be quantified**; if the impact on the model is too strong, return to a fixed `duty_max` |
| Couplings (pumps derived from the flow rate, calibration drift linked to temperature, check of the expansion of the 0.5 mm gap) | **nothing for now**: deferred to the end of development with the other secondary effects (degraded modes, TRM failures) |

**Coolant (data from the user, 25 October 2026)**: derived from the submer SmartCoolant (dielectric; in 2020: specific heat 2.26 kJ/(kg·K), heat transfer coefficient ≈ 2 050 W/(m²·K) in forced circulation, density 0.796). **2050-2060 values validated** (realistic progress): specific heat 2.5 kJ/(kg·K), heat transfer coefficient 3 000 W/(m²·K) in microchannels, density 0.8, microchannel surface multiplication ×10, maximum plate–fluid difference 40 K (plate ≤ 60 °C for a fluid at 20 °C), fluid temperature rise 10 K. The cooling capacity per face (C1, ≈ 1.6 MW) and the admissible flux (C2, ≈ 12 W/cm²) become **derived** from the fluid; inertia (C3) ≈ 190 kJ/K (50 L of fluid + 100 kg of structure). **Requirement of the user**: as for all variables, the code must absorb a later change of these values (everything derived from the file). Impact first announced wrongly (unit error in the proposal, W/m² read as W/cm² ÷ 10): ≈ 1.6 MW per face and 12 W/cm². **Values corrected while coding**: admissible flux 3 000 × 10 × 40 = 1.2·10⁶ W/m² = **120 W/cm²**, capacity **≈ 15.9 MW per face** (≈ 10.9 MW with the 2020 values): the cold plate never limits a face (at most 8 MW drawn); an S TRM in a train gives off ≈ 14 W/cm², far from the 120.

**Variables (validated on 25 October 2026, all the proposals)**: A1 transmit heat = electrical − RF; A2 always-on electronics 106.9 kW per face in the face circuit; A3 supply and distribution losses (5.5 % of the draw) in the ship circuit; A4 pumps 2 % of the heat in the face circuit; B1 2-pole Foster network + plate–fluid convection resistance derived from the fluid (steady state); B2 S 0.02 K/W (10 µs) + 0.03 K/W (1 ms); B3 Ku 0.2 K/W (5 µs) + 0.3 K/W (0.5 ms); B4 fluid at 20 °C at the inlet; B5 junction ≤ 225 °C; B6 impact measured before adoption (waveforms removed, derived `duty_max` against 0.65, effect on two missions), decision afterwards; C4 admissible plate temperature rise 10 K (buffer ≈ 1.9 MJ); C5 burst: alert + scheduler rule; D1 ship heat rejection reserved for the radar **6 MW (D, provisional, ship data)**; D2 common to the 4 faces (sum of the heats + conversion losses).

**Measurement B6 and decision (25 October 2026)**: on 16 128 S waveforms and 2 356 Ku looks, junction at most 59 °C and 57 °C, ≈ 62 °C even in continuous transmission: **no waveform removed**, no thermal limit on the duty factor. **Decision of the user**: `duty_max` 0.65 kept fixed (it reflects other limits: PAE, TRM feed); junction check disabled (`tool.thermal.junction_check` = false), junction temperature given as an output (`junction_c` of each search waveform). Only active thermal constraint: the ship heat rejection (6 MW, D); mission_veille500: 1.0 MW (17 %).

**Coding (V6.17.0)**: `radar_model.face_cooling`, `r_conv_trm`, `junction_temp_c`, `junction_check`; budget: heat of the face circuit (transmit + always-on electronics + pumps) against the capacity ("heat" load in the verdict), thermal burst against the plate buffer with a scheduler rule, ship heat (faces + conversion losses) against the rejection; 2 tests added, 1 adapted. **N3 (25 October 2026, 20.7 min)**: 197 tests pass; 746 frozen values change (new outputs only: no key figure, no waveform, no confirmation mode changes); values refrozen (`JOURNAL.md`).

### Step 4.3: scheduler (framing opened on 25 October 2026)

**Purpose**: resources are only counted on average (shares of energy and of transmit time), interleaving is assumed perfect (`frame_interleaved`, D), latency no longer exists since review 0.3, and the accumulated scheduling rules (common cadence per band, S harmonic on the Ku, lattice shift, maximum contiguous electrical and thermal transmission, calibrations, Ku burn-through, CFAR per pointing, check against the deceptive jammer, re-evaluation of time multiplexing and of superposition) are published without being applied. The step checks that the tasks fit **in time** and quantifies the **latency**. **Out of scope**: computation (4.4), global optimisation (5.2), Monte-Carlo with random arrivals (5.4), reassignment of the sectors to the faces with the attitude (5.2, 5.4).

| Framing question | Decision of the user |
|---|---|
| Blocks A (task model), B (approach), C (interleaving and eclipse), D (rules between faces and bands), E (latency), F (overload), G (accumulated rules) | validated |
| Approach | **(a) statistical balance** (occupancy, queues per priority, mean latencies and quantiles, interleaving losses) **+ (b) deterministic synthetic timeline** per face over one cycle (greedy algorithm, priorities and deadlines) to apply the rules; the discrete-event simulation remains in 5.4 |
| Latency requirement of a sector | **both**: mission key per sector, which takes precedence; otherwise derived from the time before impact |
| Priorities (corrected by the user on 25 October 2026: typo in the first version) | **P0 calibration** (without it the radar does not work); **P1 self-protection volumes** (a **checkbox** on a volume, which moves it to P1; otherwise it is an ordinary watch volume); **P2 confirmation and initiation** (do not lose a search detection: confirm and initiate as early as possible); **P3 track updates** (a few misses remain manageable); **P4 search**, with a **sub-priority per volume chosen by the operator** (P4_1, P4_2, P4_3, …) |

**Ku burn-through along the axis of a jammer (decision of the user, 25 October 2026)**: **forbidden by default**; it can only be authorised by the operator **in flight** ("live"), against real jamming, **never in mission preparation**. When authorised, the burn-through task is at tier **P3'**: scheduled at the tail of P3 (after the track updates), before the P4 search. In mission preparation, the burn-through look of step 3.2 remains an **information output** (what it would cost if the operator authorised it), outside the budget and outside the timeline.

**Variables (validated on 25 October 2026, all the proposals, with the corrected priorities)**:

| | Variable | Decision |
|---|---|---|
| A1 | Search | one task per position and per frame (transmit + listening 2R/c), period = revisit; P4_x by the sector key `search_priority` (1 = the highest priority, default 1); P1 if `self_protection` = true |
| A2-A3 | Confirmation, initiation | P2; Poisson arrivals at the rates of the face; durations and round trips of the modes |
| A4 | Track update | P3, periodic, tolerance ±10 % of the period, beyond that a miss (loss chain of 3.3) |
| A5 | Calibration | P0, every 300 s, a block of 10 ms (S) / 50 ms (Ku), delay ≤ 10 % of the interval |
| A6 | Burn-through, check | burn-through outside mission preparation (P3' in flight if authorised); check against the deceptive jammer attached to the update (P3) |
| B1-B3 | Synthetic timeline | duration = longest revisit of the face, capped at 60 s; greedy by priority then deadline, without preemption; arrivals drawn once with a fixed seed; latency quantiles from the statistical balance |
| C1-C3 | Interleaving and eclipse | loss −10 log(1 − ρ_band), ρ = time share of the transmit slots of the band; computed and flagged beyond 0.5 dB without rerunning the plan (loop in 5.2); `frame_interleaved` checked by the timeline |
| D1-D2 | Rules between faces and bands | common transmit slots per band, share set by the most loaded face (alignment cost); Ku looks outside the S slots when the harmonic covers the Ku channel |
| E1-E3 | Latency | non-preemptive priority queue + round trips + processing 1 ms (provisional, 4.4); 95 % quantile; requirement `latency_max_s` of the sector, otherwise 10 % of the time before impact (`latency_frac`) |
| F1-F2 | Overload | shedding: P4 search from the lowest sub-priority to the highest (revisit stretched), then P3 updates (period stretched, alert); P0, P1, P2 never shed (mission not feasible otherwise); outputs: effective revisit and period, latency at the 95 % quantile, what slips and why |
| G1-G5 | Accumulated rules | maximum contiguous transmission (electrical and thermal) applied in the timeline; calibrations in P0; lattice shift: rule published; automatic GO-CFAR near a limb (0.05 dB counted); frame gain of time multiplexing and of superposition quantified and published, outside the optimiser (5.2) |

New sector keys: `self_protection`, `search_priority`, `latency_max_s`; settings `scheduler.latency_frac`, `update_jitter_frac`, `processing_s`, `[tool.scheduler]` timeline duration.

**Coding (V6.18.0, 25 October 2026)**: new module `radar/plan/scheduler.py`, called by `optimizer.run` after the confirmation and tracking budget (report key `scheduler`). Task classes per face and per band drawn from the search plan and from the Ku budget (search per sector, S2, confirmations, initiations, updates, calibrations); statistical balance (Cobham waits, 95 % quantile by an exponential tail beyond the occupancy probability, shedding P4 then P3); synthetic timeline per face (greedy, without preemption, fixed seed, horizon = longest S revisit of the face capped at 60 s, recharge pauses of the storage and of the cold plate); common slots per band and eclipse; rule of the S harmonic on the Ku time; confirmation latency against the requirement; interface: "self-protection (P1)" checkbox and search sub-priority. Settings: `[scheduler]` latency_frac 0.1, update_jitter_frac 0.1, processing_s 1 ms (D), calibration_max_delay_frac 0.1, eclipse_flag_db 0.5; `[tool.scheduler]` horizon_max_s 60, seed 1; 4 tests. Deviations from the framing, **to be reported**:
- **G4** (automatic GO-CFAR near a limb, 0.05 dB counted): only **advised as an output** (`go_cfar_advised`), the cost does not yet enter the balance (difference of 0.01 dB with the CA-CFAR);
- **G5** (frame gain of time multiplexing and of superposition): **not quantified**; with interleaving checked, the wait for the echoes is already hidden and the gain is zero in this model; to be taken up again in 5.2 if interleaving becomes imperfect;
- trial on mission_synthetic_mix: S slots 2.4 % (eclipse 0.10 dB), all latencies held (7.7 ms for KV against 2 s), no shedding, no late update.
- **N3 (25 October 2026, 19.6 min)**: 200 tests pass; 103 frozen values change (new outputs only); on the test missions, S slots from 0.1 to 4.3 % of the time (eclipse 0.004 to 0.19 dB), all confirmation latencies held (1.4 ms to 0.11 s at the 95 % quantile), no shedding; `test_every_parameter_is_read_by_the_code` found entries read only when their function is called (always-on consumption, thermal inertia): now read at load time; values refrozen (`JOURNAL.md`).

### Step 4.3 bis: order of the pointings within a volume (opened on 25 October 2026)

Inserted by the user between 4.3 and 4.4 (the rate of pointing changes and the simultaneous listenings feed 4.4; the real order is mainly used in 5.4). Reference script analysed at the user's request: `RADARv5/geom_v1_scan_visualizer_realtime_PLANE_PROJ_PSCLB.py` (RADARv5 obsolete as a source: ideas only). It lays rings in an approximate angular plane and orders the pointings by PSCLB (cells of 5° × 5°, always the least visited: progressive uniformity; then proximity to the previous pointing). Retained: the principle of **progressive uniformity** (a frame stretched or interrupted by shedding degrades uniformly) and the regular revisit; set aside: the script's grid (the model has the exact hexagonal grid in (u, v)), the proximity bias (changing pointing costs nothing with digital true time delay per TRM; at most a tie-breaker). Reminder given to the user: the broadening of the beam at large scan angles is physical (projected aperture D cos θ) and exactly rendered in (u, v) (number of pointings, gain in cos θ, active mismatch, accuracy in 1/cos θ); only the real element pattern is missing (open point).

| Question | Decision of the user |
|---|---|
| Order option | **(2) low-discrepancy order** (Halton or bit reversal) on the (u, v) grid of the search plan, tie-break by proximity or position number; with a shift of the grid at each frame, duration per scan-angle bin, multibeam groups, insertion by priority, revisit per direction and uniformity as outputs |

**Variables (validated on 25 October 2026)**: V1 bit-reversed Morton order (two-dimensional van der Corput) on the (u, v) pointings, tie-break by number; V2 cycle of 3 grid shifts, 0, (a + b)/3, 2(a + b)/3; V3 duration of each pointing = transmit time of the waveform of its bin (shortened pulse of the plan); V4 consecutive pointings grouped by "positions per pass" in multibeam; V5 revisit per direction measured in the timeline, alert beyond 10 %; V6 uniformity at 10, 25 and 50 % of the frame (share of the 5 × 5 coarse cells visited against the ideal); V7 the timeline of 4.3 serves the real pointings in order, the statistical balance does not change.

**Coding (V6.19.0)**: `radar/plan/scanorder.py` (hexagonal grid of the plan in (u, v) per face, shifts, order, durations per bin, multibeam groups, measurements); the scheduler uses it in its timeline and publishes per volume and per face the number of pointings, the transmit time of one frame, the uniformity, the mean jump and the pointing rate (inputs of 4.4), and the revisit spread; settings `[tool.scanorder]` (n_shifts 3, coarse_cells 5, fractions 0.1 / 0.25 / 0.5, revisit_flag_frac 0.1); 2 tests. Tuning: the quantisation of the positions must be **coarser than the spacing between pointings** (2^L cells per side, the largest power of 2 below the extent / the spacing), otherwise the fine bits scramble the order. Trials: real pointings at 1-4 % of the plan's positions (discretisation); uniformity 0.76 to 0.96 from 10 % of the frame, 0.92 to 1 at 50 %; revisit spread ≈ 10 ms over 120 s; mean jump 14 to 50° (at no cost with digital true time delay).

**N3 (25 October 2026, 21.6 min)**: 203 tests passed; only the frozen values (snapshots) changed (189 values: new outputs `scan` and `revisit_spread_s`, start delays of the timeline shifted by a few ms by the real pointings), refrozen. Real pointings: 0 to +20 % above the estimate from the plan's area (edge effects of small volumes); uniformity at 25 % of the frame 0.92 to 1.0 on large volumes, down to 0.36 on small cut-up volumes. Test bench correction: the `model` case kept the internal object of the Ku look space (its memory address changed at each run); it is removed from the output.

### Step 4.4: computation and data (opened and coded on 25 October 2026)

**Framing validated by the user** (all the proposals A1 to F3); instruction: all the values of block C (and the others) must be able to change as the architecture is refined, so nothing is written in the code (section `[compute]` of `radar_system.toml`).

- **A, architecture**: hierarchical chain. Each TRSA brings its channels down to the signal band (digital frequency conversion, complex samples at `adc_oversampling` × the band, I and Q on `iq_bits` = 16). In S it sends its 50 raw channels to the face processor (`transport_S = raw`: forming 43 beams locally would send more data); in Ku it forms partial beams (`transport_Ku = subarray_beams`, 1 250 channels for a few beams). Beamformer: 64 simultaneous beams per face in S, 16 in Ku. Anti-jamming on the 196 TRSA outputs (`nulling_dof = trsa`). The Ku ADCs are always powered; their data are processed only during the Ku looks.
- **B, load** per look (S search, Ku confirmation, track update): beamforming 8 operations per complex multiply-accumulate × channels × beams × fs × listening duration; compression 10 N log₂N per pulse, beam and polarisation; velocity and acceleration banks 8 × hypotheses × cells (×4) × pulses, plus the Doppler FFT (×4); CFAR 10 operations per cell and hypothesis; anti-jamming N² per training sample (2 N samples), N³/3 per inversion, application of the weights, on a face that a jammer illuminates; tracking 10⁴ operations per update. Averages = sum of the rates × costs; listening windows open simultaneously by Little's law (sum of the rates × listening durations), simultaneous beams = this number rounded up × the beams of the largest dwell (upper bound).
- **C, 2050-2060 technology** (optimistic end): 0.01 pJ per operation (memory included), 0.05 pJ per transported bit; `power.dbf_kw` (50 kW) becomes the **ceiling** of the computation power, of which 20 % is always consumed; capacity = (ceiling × 0.8 − transport power) / energy per operation; links 4 Tbit/s per TRSA, 400 Tbit/s at the input of the face processor.
- **D, latency**: the data reach the processor during the listening; after the end of the dwell there remain the delay of a link slower than the stream (zero here) and the computation at the capacity left by the average load. It replaces `scheduler.processing_s` (1 ms provisional, key removed).
- **E, in flight**: the computer applies the mission preparation plan, the scheduler and the tracking, and reselects a waveform from precomputed tables when the measured spectrum changes: `reselect_ops_per_entry` (10³ operations per waveform × bin pair, **D**: proposed value kept by the user, to be reviewed at the end of the model's development, step 5.7); the complete reoptimisation remains in mission preparation or in 5.2; the "attitude" part is in 4.5.
- **F, connections**: latency computed in the scheduler; alerts on beams, links, face input and computation load; computation power reported per face.

**Coding (V6.20.0, 25 October 2026)**: new module `radar/plan/compute.py`, called by `optimizer.run` after the Ku budget and before the scheduler (report key `compute`); the Ku budget exports the counts of its looks (`ku_confirm_wf` per sector, `wf_params` per tracking bracket). Beams of a dwell = receive beams per position × positions of the dwell (the field of a partition already counts the positions of its sub-beam: × number of transmitted beams). 3 tests. Deviation from the framing, **to be reported**:
- **F1**: the power and heat balances that size the plan (optimiser, Ku budget) keep the 50 kW **ceiling** as the always-on consumption: the computed consumption depends on the Ku load, computed after them, and a loop would require redoing the plan. The real consumption (≈ 10 kW per face on the test missions) and the corrected draw and heat (`non_tx_kW_actual`, `bus_draw_MW_actual`, `face_heat_kW_actual`) are reported alongside; the complete loop is to be done with the global optimiser (5.2). **Accepted by the user on 25 October 2026.**
- Trials: computation load 10¹¹ to 2·10¹⁶ op/s per face (the maximum: velocity banks of a sector with surface clutter) against a capacity ≈ 4·10¹⁸ op/s (≤ 0.6 %); simultaneous beams up to 42 in S (out of 64) and 7 in Ku (out of 16); links 0.2 Tbit/s per TRSA in S; coherent buffers up to 167 GB on one face (clutter sector: no memory capacity is set, output only); processing latency 0.01 µs to 5 ms.

**N3 (25 October 2026, 20.7 min)**: 206 tests passed; only the frozen values (snapshots) and the test of the computation invariants (which reads them) changed, refrozen (92 values: new output `compute`, counts of the Ku looks, confirmation latencies with the computed processing latency). **New alerts** on two test missions: S waveforms in partitioned transmission (4 sub-beams over 13.7 positions) require 155 to 171 simultaneous receive beams against 64 at the beamformer. The optimiser does not yet know this capacity: to be brought into the choice of the waveforms (with the loop of 5.2, or earlier on the user's decision).

**After the N3 (decisions of the user, 25 October 2026)**: beamformer raised to **512** simultaneous beams in S and **32** in Ku (the partitioned waveforms of the test missions require up to 171; negligible computation cost); **memory of 4 TB per face** for the coherent buffers (optimistic end of 0.5 to 4 TB) and **memory bandwidth of 50 TB/s per face** (provisional), two new checked resources (`compute.memory_tb`, `compute.memory_bw_tbps`); memory traffic counted with **a single read per dwell** (the velocity and acceleration banks work in the processor's internal memory; one re-read per hypothesis gave 10 800 TB/s on a clutter sector). Beam capacity in the optimiser: with the loop of 5.2 (no more overrun on the test missions).

**N3 (25 October 2026, 20.5 min)** after these decisions: 207 tests passed; only the frozen values (snapshots) and the memory test (which reads them) changed, refrozen (112 values, all under `compute` and the alerts); no more computation alert on the test missions.

### Step 4.5: in-flight re-pointing (opened and coded on 25 October 2026)

**Framing validated by the user**: blocks B, C, D, E, F as proposed; maximum angular rate **30 °/s** and maximum angular acceleration **15 °/s²** (values from the user, editable in `[repointing]` of `radar_system.toml`); navigation at 100 Hz, delay 5 ms, attitude knowledge 1″ and rate knowledge 10⁻⁴ °/s (1 σ per axis), tolerance 0.05 beamwidth, 100 operations per pointing.

- **B, loop**: the grid of a volume is fixed once per frame in its own frame; each pointing is converted to face (u, v) at its transmission with the latest navigation message extrapolated by the measured rate, and transmitted by the face that sees it at that moment; the receive beams are formed with the attitude at reception; `ship` volumes do not move, the limb follows the altitude at each message.
- **C, errors**: at a transmission, the navigation is at most delay + one interval = 15 ms old; mean square error E[r²] = 2 (σ_att² + (σ_rate × age)²) + (½ α age²)² (the unmeasured acceleration, worst case, dominates: 6.1″ over 15 ms). Search: mean two-way loss 2 × 12.04 E[r²] / beamwidth², added to the losses of each band (`nav_pointing`, at the top of the band, narrowest beam): 3·10⁻⁵ dB in S, 8·10⁻⁴ dB in Ku; error 0.0012 beamwidth in S and 0.0059 in Ku against 0.05; tenable acceleration 648 °/s² in S, 131 °/s² in Ku. Tracking: the error per axis (4.4″) adds in quadrature to the pointing error of the filter (3.3).
- **D, migration**: a volume that is not tied to the ship crosses a face boundary in (its extent on the face) / 30 °/s, i.e. 0.3 to 1.3 s on the test missions; during that time the neighbouring face must carry its load (load of the face + load of the sector ≤ 1, otherwise alert). The check over the whole attitude envelope moves to phase 6 (decision of 27 October 2026: no envelope in mission preparation); the verdict of 5.3 takes up the migration at the mission's attitude (transient state).
- **E, computation**: 100 operations per pointing and, once per frame, per raster direction for the mask of a volume not tied to the ship: function `repointing` of the budget of 4.4 (≈ 10⁷ op/s per face, negligible).
- **F**: loss and tracking error connected into the balance; alerts "acceleration not tenable" and "migration beyond the margin of the face"; rotating ship in the 3D view deferred to phase 6.

**Coding (V6.21.0, 25 October 2026)**: new module `radar/track/repoint.py` (report key `repointing`), `nav_pointing` loss in the band losses, navigation error in the pointing of the track model, computation function `repointing`; 2 tests. Deviation from the framing, **to be reported**: the maximum rate and acceleration are settings of the parameter file (editable), not mission keys; a value per mission would require a band loss specific to the mission (to be taken up again in 5.1 if needed). The angular rate does not enter the pointing error (it is measured and compensated): it only affects the migration.

**N3 (25 October 2026, 23.8 min)**: 207 tests passed. Frozen values (snapshots) changed (3 774 values: the `nav_pointing` loss shifts all ranges by at most 0.04 %, new re-pointing outputs; no waveform set, frequency, confirmation mode or status changes), refrozen. Two other failures, corrected: the model's internal test run as a script (relative import of the new module, fallback added) and the test "inertial frame at identity attitude = ship frame" (an inertial volume re-points in flight whatever the attitude of the moment: the re-pointing work and its totals may differ, test adapted).

### Step 5.1: enriched mission model (opened and coded on 25 October 2026)

**Framing validated by the user**: A (operational settings in the mission) validated; B RCS tables per presentation, **12 azimuths × 7 elevations** (every 30°, 84 values per class), filled from the known values; all possible aspects; **detection at the worst aspect** (`tool.targets.aspect_policy = worst`), **except the RV, taken head-on** (it aims at the ship: nose and seeker towards the radar); object-to-object spread and optical cone kept; C a single phase, **mission switch authorising jammer burn-through** (then budgeted and scheduled in P3′); D no standard volumes; E no ceiling on looks; F choice of the class and new settings in the interface, **provisional interface** (a complete HMI will replace it in phase 6).

- **P1, settings**: mission `confirm_p_min`, `ship_rate_max_dps`, `ship_accel_max_dps2` (the `nav_pointing` band loss remains sized by the file, a more severe mission is flagged with the missing loss); volume `confirm_p_min`, `pd` (cumulative search Pd, carried by the search criterion down to `solve_look`), `fa_rate_per_s` (in place of `fa_per_rr`); bracket `pd_update`, `p_discrimination`. Outputs `pd_cumulative`, `fa_per_rr`, `confirm_p_min` per sector.
- **P2, library**: table `aspect_rcs_db` per class (D): RV 0 / +2 / +5 / +10 / +15 dB at 0 / 15 / 30 / 60 / 90° from the nose, rear symmetric; SHIP 0 → +10 dB in profile; DECOY, DEBRIS, GENERIC, ST flat. Bilinear interpolation on a 2° grid that contains the nose. Policies: `worst` (lowest total RCS, optical included within its cone), `frontal` (at the aspect offset of 3.3), `mean` (average per solid angle). The mean would have given RV × 1.9 and SHIP × 1.5 in range: set aside by the user. With the current tables, **no detection range changes**. Spreads (D): RCS 3 dB (RV, DECOY, SHIP), 5 dB (DEBRIS, GENERIC), 0 (ST, reference of the test bench), depolarisation 2 dB (0 for ST); optical cone of the RV ±5°. Discrimination: aspect spread (except for a class seen head-on) and object spread, systematic terms of the RCS and depolarisation indices (RV / DECOY after 5 looks: RCS index 20.5 → 6.4).
- **P3, burn-through**: `burn_through_allowed` (false by default); when authorised, the Ku burn-through look of a sector out of search range because of its self-protection jammer enters the budget of the faces (one look per revisit, distributed like the positions of the sector) and the scheduler in P3′ (class (3, 1), after the updates, before the search).
- **P4, interface**: "Mission settings" group; in the volume form, target class (values displayed, overrides flagged), cumulative Pd, false alarms per revisit or per second, the volume's `confirm_p_min`; columns `pd_update` and `p_discrimination` of the brackets. A value equal to the file is not written into the mission.
- Deviations to be reported: the spreads per class are a choice of the tool within the validated range (3 to 5 dB); the aspect spread does not apply to a class seen head-on.

**N3 (25 October 2026, 22.2 min)**: 211 tests passed; only the frozen values (snapshots) changed (291 values: new mission, burn-through and presentation outputs, separability of the classes with the spreads), refrozen; no waveform set, frequency, confirmation mode, status or range changes.

### Step 5.2: global optimiser (25 and 26 October 2026, model V6.23.0)

**Framing validated by the user**: A fixed-point loop over the existing optimisers; B objective "most loaded face of the mission", then sum of the loads; C the ship's 8 MW distributed in proportion to the need; in case of shortage or tie, priorities by tiers, all faces taken together: P0 calibration and always-on, P1 self-protection, P2 confirmations and initiations, P3 tracking by target class (RV > SHIP > DECOY > DEBRIS > others), P3′ burn-through, P4_n search (a P1 of antenna 2 goes before a P3 of antenna 3); points handled in 5.2: 1 cost of the false alarms, 2 distribution of the 8 MW, 3 eclipse, 4 real power of the computation, 5 beam capacity, 7 secondary criterion, 8 tables for flight; point 6 (imperfect interleaving, GO-CFAR) deferred to 5.4; at most 3 passes, at most +30 % of time.

- **P1, distribution** (`radar/plan/allocation.py`, key `power_allocation`): need of each face broken down by tier (always-on with the **real** power of the computation of 4.4, pumps; P1 search; confirmations; tracking by class; burn-through; P4_n search), equal to the real power drawn by the face (to within 0.1 kW); sufficient power: in proportion to the need under the ceilings (feeder 8 MW, operator ceiling), the surplus of a capped face carried over to the others; shortage: tiers served in order, the last one in part, tenable RR (search) or number of tenable tracks (tracking), alert "mission not tenable" if P0 to P2 is not served in full. Checked on the test missions (need 0.73 to 0.90 MW) and on a simulated shortage (ship brought down in memory to 0.5 MW, file unchanged).
- **P2, couplings in the choice of the search waveforms** (internal sector keys filled by the loop): `_fa_energy_J` (Ku confirmation energy of a false alarm, added to the energy of each position in proportion to the false alarms of the candidate); `_eclipse_db` (eclipse loss of the common slots, applied to the ranges like the T_sys factor); permanent filter of the candidates of which a dwell requires more beams than the beamformer (512 in S). Without these keys, the outputs are identical to the frozen values (snapshots). Finding on point 1: with the `fa_rate` policy (2.3, default), the number of false alarms per revisit is fixed, their Ku cost does not depend on the waveform (≈ 25 W for a face of 1.8 MW); it only matters in `pfa_cell` mode.
- **P3, fixed-point loop** (`optimizer.run` → `_assemble`, `_couplings`, `_mission_choice`, key `global_opt`): each sector keeps up to 6 alternatives (frequency, lattice spacing) with the same coverage and the same range; after each assembly of the budgets, the eclipse is fed back only beyond `scheduler.eclipse_flag_db` (0.5 dB), the cost of the false alarms only in `pfa_cell` mode; the global choice retains, sector by sector, the alternative that lowers the most loaded face of the mission (S energy and time, confirmations and tracking included), then the sum; only the affected sectors are replanned (`_force_plan`: a single frequency evaluated); stop when nothing changes, at most `tool.global_opt.max_iterations` = 3 passes. On the test missions: no change (the loads add up face by face and the distribution between faces is set by the geometry: the best choice for each sector on its own is also the best for the mission), time unchanged. Settings `[tool.global_opt]` max_iterations 3, alternatives 6; 3 tests.
- **P4, margin reuse** (rule added by the user on 26 October 2026, `radar/plan/margin.py`, key `margin_reuse`): the requested RR of a volume is a **minimum**; if the resources have margin (an "easy" mission), the radar shortens the revisits up to the utilisation **X = `auto_alloc_max`** ("allocation auto max", **one value per mission**, default **0 = disabled**, `[tool.global_opt]`). Example from the user: a volume at RR 20 s can run at RR 2 s if X is high enough. Decisions of the user:
  - **priority tier**: the reassigned margin is tier **P5**, below the P4_n search (the first given back in case of overload, before any shedding);
  - **X applies to the sizing resource**: ship energy (need / 8 MW, shared by the faces), and per face energy (need / feeder or operator ceiling), S and Ku time, heat, computation, memory, memory bandwidth, beams;
  - **the same factor g for all volumes**, P1 (self-protection) included, raised together (filling): the volumes of a face that reaches X stop, the others continue; a volume straddling several faces is bounded by the most loaded one;
  - **optional minimum RR per volume** (`rr_min_s`), **with no default value: it is up to the operator to specify it** (the user, 26 October 2026; a credible RR is of the order of 1 to 2 s; without a floor, the reuse can go down to useless values, 0.09 s in the trial);
  - **false alarms frozen per second** (`fa_rate` policy: the Pfa per cell falls as 1 / g, the confirmation load does not move);
  - **only the RR for now** ("search further", "lower-priority volumes better served": to be refined later);
  - **plan kept** (waveforms, lattice spacing, pulse scale per bin): only the revisit speeds up, real RR = RR / g; the **cumulative detection range at the real RR** is computed and published per bin (`range_km_at_rr_real`, at full pulse like `range_km_at_bin_max`);
  - the verdict remains based on the requested RR; the real RR is an output;
  - **the rule also applies in flight** (phase 6): the radar dynamically allocates to and takes back from the various functions according to the load, the needs and the resources.

  Implementation: a probe (all searches at g = 2) gives the slope of each resource, distributed between sectors in proportion to their energy on the face (energy, heat), their S time (S time) or their pointing rate (the others); filling; complete assembly of the budgets at the real RRs; a non-linear resource (scheduler, heat) is corrected by the secant of the last two points and the filling redone, at most `reuse_corrections` = 2 times (tolerance 0.5 point); the share of search due to the shortening is a P5 tier of the distribution of P1 (`power_allocation` at the real RRs published in `margin_reuse`); the new alerts at the real RRs are published (prefix "at the real revisits"). Provisional interface: "Allocation auto max" in Mission settings, "RR min" in the volume form; real RR displayed in the sector result. 4 tests.
  - Trial, `mission_example` at X = 80 %: nominal utilisation 22 % on each face (Ku beams: 7 out of 32, a resource that does not depend on the RR), energy 4 % of the ship; real RRs S01 20 → 0.09 s (g = 224, bounded by the energy of F1, operator ceiling 2 MW), S02 5 → 0.068 s and S03 120 → 1.6 s (g = 74, bounded by the energy of F2); cumulative ranges +56 % (S01), +89 % (S02), +66 % (S03); ship at 60 %; 4.4 MW in P5. With `rr_min_s` = 5 s on S01: g = 4, range +19 %. New alert at the real RRs: eclipse of the common slots 0.54 dB (not fed back into the plan). Time: two more assemblies and one resolution of the ranges per sector (59 → 119 s cold).
  - **Deviations to be reported**: under the `pfa_cell` policy, the Pfa per cell is an operator setting, kept: the false alarms per second rise with g (counted in the load); the simultaneous beams enter X but do not depend on the RR (they never bound g, they can only set the published nominal utilisation); the scheduler does not separate the P5 share of the search (a single class per volume, the separation in flight is in phase 6).
- **P5, tables for flight** (26 October 2026, framing validated by the user, all the proposals):
  - **A, content**: per sector, one search plan per centre frequency evaluated by the search (its best lattice spacing): frequency, spacing, occupied band, coverage, share of the positions short of the range, worst range, energy and time loads of the most loaded face, number of bin groups; the retained plan first; plans already computed during the search, no extra computation;
  - **selection**: at most **8 entries** (`compute.flight_table_entries_max`, D), spread over the band (the frequency furthest from those already kept, the search ranking in case of a tie);
  - **degraded entries kept** (question 1: yes): a plan that leaves more of the sector unscanned or more positions short of the range than the retained plan is marked `degraded`;
  - **B, in-flight rule**: if the occupied band of the current plan becomes jammed or forbidden, the computer takes the best entry whose band is free and whose load fits on the face (a non-degraded entry first), otherwise an alert then shedding according to the priorities;
  - **C, size**: **64 bytes per entry and per bin group** (`compute.flight_table_bytes_per_entry`, D); memory of the face = sum of the tables of the sectors it serves, added to the coherent buffers against the 4 TB (`flight_tables_TB`) and in the "memory" resource of the margin reuse;
  - **D, cost**: `reselect_ops` = 10³ operations × number of entries × bin groups of each one (instead of waveforms × bins of the retained plan);
  - **E, output**: key `flight_table` of each sector (entries, bytes, degraded, worst fallback) and a line of the console report;
  - **Ku** (question 4): S search only; the fallback of the Ku confirmation frequency is referred to 5.7.

  Coding: `optimizer._flight_table` (in `_best_plan`, before the conversion of the plan into bins), `_merge_flight_table` (a sector replanned by the global loop on a single imposed frequency keeps the table of its search, the entry of the imposed plan replacing the entry closest in frequency); `compute` (memory, reselection cost); 2 tests. Trials: `mission_example` (calm spectrum: 3 centres evaluated, approximation A6) 3 entries per sector, 0.8 to 2.9 kB; `mission_environment` (congested spectrum) 8 entries out of 18 to 19 centres, 4.5 to 6.1 kB per sector; sector E_EARTH has 5 degraded entries (2.6 to 5.5 % of positions short of the range, one with 15.5 % unscanned beyond 2.85 GHz). Negligible memory (≈ 10⁻⁸ TB per face). **Deviation to be reported**: in a calm spectrum, the table has only 3 entries (the centres evaluated by approximation A6); a richer fallback would require evaluating more centres in mission preparation.
- **P6, verdict and closure** (26 October 2026, formula validated by the user): the energy load of a face in the verdict is **need / allocation** of P1 (`optimizer._energy_verdict`, after the distribution in the assembly); limiting resource, status and remaining margin recomputed, `alloc_MW` added; relaxation advice when the energy exceeds 1; the face feeder and the operator ceiling remain checked separately. Model V6.23.0.
- **N3 (26 October 2026, 23.0 min)**: 220 tests passed; only the frozen-value (snapshot) tests and `test_tracking_loads_add_up` (which reads them) failed before the refreeze. 311 values change: new outputs `power_allocation`, `global_opt` (one pass on each test mission: no coupling above its threshold, no better alternative for the mission) and `flight_table`; reselection cost counted on the tables (for example 48 000 → 96 000 operations); energy load of the faces ≈ −0.02 (the need takes the real consumption of the computation, ≈ 10 kW instead of the 50 kW ceiling; with the 2 MW operator ceiling of the test missions, load = need / 2 MW; the mission without a ceiling has the same load on the 4 faces, total need / 8 MW). No waveform set, frequency, confirmation mode, range, face status or limiting resource changes. Refrozen (`JOURNAL.md`). The margin reuse, disabled by default, produces no output on the test missions.
- **P7, reallocation and saturation** (26 October 2026, after the closure of 5.2; rule of the user, synthesis in §7.15 point 10; diagram of the allocation logic made the same day; coded in V6.24.0). Starting point (the user): the margin goes to the search by default; in tracking saturation, if the limiting resource is shared between S and Ku, the tracks beyond the specification are taken by taking back the search margin without making it fall below its specification (example: X = 80 %, specification at 50 %, 30 points to the search; 105 tracks for 100 specified: the 5 extra take back part of the 30 points).

| Question | Decision of the user |
|---|---|
| Q1 scope, number of extra tracks | a = available resource / cost of one track; at worst, the search falls back exactly to its specification |
| Q2 parameters of the extra tracks | those of their bracket |
| Q3 where to take back the margin | a single g common to all volumes |
| Q4 order of service | RV > SHIP > DECOY > DEBRIS > others, then the closest |
| Q5 beyond the margin | "unmanageable saturation"; below it, "manageable saturation" |
| Q6 resource specific to one band | unmanageable saturation for now (then Ku levers, Q16); out-of-specification modes per band later |
| Q7 `auto_alloc_max` = 0 | no reallocation |
| Q8 mission preparation output | per bracket: alone, then cumulative |
| Q9 place | computation in 5.2 P7, state in the verdict in 5.3, in-flight rule in phase 6 |
| Default RV > search | observed (extra tracks below the search); replaced by the user's two-mode rule `PRIO_SEARCH` / `PRIO_TRACK` (§7.15 point 10), formulas t and c validated |
| Order of the classes | tracks lengthened by class, in `PRIO_SEARCH` as in `PRIO_TRACK` when the search can no longer give anything back |
| Order of the search | degraded in the P4_n order; P0 and P1 untouchable (a volume not declared P1 accepts being degraded) |
| Q10 nominal `PRIO_TRACK` | volumes at their specified RR, only the tracking rate changes |
| Q11 forbidden reallocation | manageable saturation uses the free resource; unmanageable saturation is not a permitted reallocation |
| Q12 lengthening of the tracks | strict order of the classes (common t and weighting set aside) |
| Q14 share beyond the ceiling | safety reserve never consumed → `load_ceiling` separate from `realloc_mode` |
| Q16 Ku time limiting | levers: remove P3′, Ku confirmations to S2, then tracks by class |
| V1 default `load_ceiling` | 0.80 (D), to be recalibrated in 5.4 |
| C1 floor of the tracks | t_max per class at p_loss_max = 1 % per update (D), bounded by `latency_max_s` |
| C2 floor of the search | `rr_max_s` if given, otherwise derived from the cumulative range |
| C3 order of abandonment | `PRIO_TRACK`: volumes, tracks, P2; `PRIO_SEARCH`: tracks, volumes, P2 |
| C4 P2 unreachable | major alert, P0 and P1 only, no more track creation |
| C5 mission preparation output | add the entry into critical saturation and the first abandonment |
| `NONE` in saturation | like `PRIO_SEARCH` without margin reuse |
| V2 to V7 (framing of P7) | `rr_min_s` per bracket; `auto_alloc_max` removed (refusal with a message); alert between `load_ceiling` and 1, fault beyond 1; probe of max(1, 10 % n) tracks; time budget +30 %; extra tracks distributed between faces like their bracket |
| Floors of the reuse | **1 s for the search, 0.1 s for the tracking** by default (the tracking rate went up to 1 ms in the trial) |
| Q17, Q18 | "bracket alone" values by flagged linear extrapolation, only the cumulative value is checked; cumulative = the same fraction of n for all brackets |
| D1 to D5 | method of the floors, of the critical saturation (1/T approximation), of the Ku levers and of the first abandonment validated |
| Computation time | overrun accepted (mission with tracking: +140 % in `NONE`) |

  Coding in 5 passes (P7a settings, P7b `PRIO_TRACK`, P7c table of manageable saturation, P7d critical saturation, P7e report and documents), model **V6.24.0**: `radar/plan/margin.py` (`realloc_mode`, `load_ceiling`, `ceiling_flags`, common filling `_solve` for the volumes and the brackets, `_back_off`, `reuse_tracks`, `saturation`, `_cumulative`, `track_floors`, `search_floors`, `_ku_levers`, `critique`), `radar/plan/allocation.py` (accelerated share of a bracket in P5), `infra/mission.py` (checks), `radar/track/tracking.py` (loads per confirmation mode), provisional interface ("Reallocation", "Load ceiling", "RR min" column of the brackets), entry `tracking.p_loss_max` (D). 13 new or adapted tests.
  - Trials (`mission_synthetic_mix`, test mission values, not a performance): `PRIO_TRACK` without a floor raised the rate to 1 ms (Ku beams at 656 % before the bisection); with the floor, KV/0 and KV/1 at 0.1 s, 2 assemblies (+30 %). Table: t_max 3.37 s (KV/0) and 2.48 s (KV/1); manageable extra tracks 5 403 and 10 807 alone (Ku beams of F1), cumulative p = 831 checked; entry into critical saturation +18 229 and +13 401 alone, cumulative p = 2 008 checked; first abandonment: tracks of KV/1 in `NONE`, volume SHIPW in `PRIO_TRACK`; maximum revisits derived beyond the probe (× 16).
  - **N3 (26 October 2026, 34.6 min)**: 232 tests passed; only the 9 frozen-value (snapshot) tests failed before the refreeze. 121 values change, all additions: `alternatives[mode].faces` of the Ku budget, key `saturation` on the three missions with tracking, one new alert on `mission_sky_demo` (cumulative value of the critical saturation brought back by bisection, energy of F2); no waveform set, frequency, confirmation mode, range, status, load or limiting resource changes. Refrozen (`JOURNAL.md`).
  - **Deviations to be reported**: linear extrapolation of the "bracket alone" values; 1/T approximation of the cost of a lengthened track (optimistic); Ku levers not applied in the verification assembly; the memoisation of the Ku budgets per sector, tried for the computation time, brought nothing and was removed.

### Step 5.3: validation engine (opened on 27 October 2026)

**Scope** (question from the user): step 5.3 concerns **mission preparation**, not real time. It judges the plan computed offline on the mission's navigation snapshot ("in this state, does the radar hold the mission, and if not, why and what should be relaxed?"). The in-flight saturation rule, dynamic reallocation and shedding stay in phase 6; the verdict only takes over the saturation **state** computed by step 5.2 (P7).

**No attitude envelope in mission preparation** (decision of the user, 27 October 2026): mission preparation computes on **a single** navigation message, with the full model. The real-time tool (phase 6) will take over a simplified and recalibrated version of the mission preparation model, less precise but robust, played live on the evolutions planned by the scenario (attitude, objects). The proposed "envelope" pass P5 is withdrawn; the referrals of the envelope (3.0 Q2, migration on the envelope, navigation taken from the scenario's envelope) move to phase 6.

**Framing validated** ("ok for the suggestions", 27 October 2026):

| Question | Decision |
|---|---|
| Q1 states | three states per constraint: OK, ALERT, NOK; for a resource, OK up to `load_ceiling`, ALERT up to 1 (safety reserve eaten into), NOK beyond |
| Q2 `track_margin_warn` | withdrawn (replaced by `load_ceiling` and the distribution by tiers) |
| Q3 global verdict | NOK as soon as one constraint is NOK (the operator's specification is not held); each constraint carries its priority tier, the tiers in default are listed; "P2 unreachable" remains the major alert of P7 |
| Q4 short range | ALERT within the sector's `short_tol` tolerance, NOK beyond, with the fraction of short positions |
| Q5 quantified advice | (c) analytical estimate by default, verified calculation (bisection) on request; the verified result is the one that counts |
| Q6 levers | range, RR, sizing RCS, tracks per bracket, tracking accuracies, power ceilings of the faces, confirmation mode |
| Q7 redundancies | "the plan of A holds the need of B" (`radar/plan/redundancy.py`); overlap between faces as quantified information (load that the neighbouring face can take over), without changing the plan |
| Q8 sensitivity | ~~RCS: two figures (frozen plan, re-optimised plan); speed and Swerling: frozen plan only~~ **withdrawn** with P4 (see below) |
| Q10 presentation | JSON key `verdict`, text report of `optimizer`, table in the Results tab (final interface in 5.5) |

**Breakdown**: P1 table of constraints and verdict; P2 quantified advice; P3 redundancies and overlaps; ~~P4 sensitivity to the threat~~ (withdrawn).

**P4 sensitivity to the threat withdrawn** (decision of the user, 27 October 2026): the engine validates the mission **with the values it is given** (those of the sector if the operator has entered them, otherwise those of the chosen class); it does not search how far the threat can deviate from these values. For another assumption, the operator edits the class or overrides the sector and runs the calculation again. Decision Q8 and the referral of step 2.4 are closed; to be revisited later if time allows.

- **P1, verdict** (coded on 27 October 2026, model **V6.25.0**, `radar/plan/validation.py`, key `verdict`, called at the end of `optimizer.run`): every constraint is a **load = need / limit**, of one of three kinds:
  - **resource** (energy need / allocation of P6, S and Ku time, heat, computation, memory, memory bandwidth, S and Ku beams, TRSA link, processor input, computation power, storage per look; ship energy need / 8 MW, ship heat rejection): OK up to `load_ceiling`, ALERT up to 1, NOK beyond;
  - **requirement** (plan found, range, revisit within the mission, admissible confirmation mode, confirmation P (load = (1 − P) / (1 − `p_min`)), confirmation latency, period and range of each tracking bracket, discrimination, tier of the 8 MW distribution served in full, feasible scheduling, shedding): OK up to 1, NOK beyond; ALERT for a short range within `short_tol` (load = short fraction / tolerance) and for a discrimination reached below the shortest range of interest;
  - **transient** (migration between faces when the ship turns, navigation pointing error, acceleration beyond the one used to size the losses): OK up to 1, ALERT beyond.
  The storage and the heat of a packed revisit burst are **scheduler rules** (it spreads the emissions, steps 4.1 and 4.2): state OK with the note; the synthetic timeline of 4.3 goes to ALERT if recharge pauses or late updates remain. The S harmonics in the Ku channel remain scheduler rules (text alerts). Outputs: state of the mission (NOK, ALERT, OK; INCOMPLETE if the calculation is cancelled), count, **limiting resource** of the mission (the highest resource load) and of each face, priority tiers in default, **saturation** (state at the specification: nominal, reserve eaten into, oversubscribed or P2 unreachable; mode; per bracket, additional tracks manageable alone and cumulatively, critical threshold, t_max; first abandonment), and the full table.
  - Trials on the nine test missions (frozen values V6.24.0, test mission values, not a performance): 88 to 136 constraints per mission; `mission_sky_demo` **NOK** (EARTH: no admissible confirmation mode, P2; short range 0.7 % in ALERT); `mission_environment` **NOK** (E_EARTH: 1.3 % of short positions for a tolerance of 1 %); `mission_veille500` ALERT (VEILLE_KV: 0.3 % of short positions); the six others OK. Limiting resource: Ku beams of F1 at 21.9 % on most missions (whole peak of beams), energy of F4 at 24.8 % on `mission_frames`, memory bandwidth of F1 at 51.5 % on `mission_environment`.
  - Intermediate pass: N2 only, frozen values not refrozen (rule of §1.3: one pass out of two); the test that compares the frozen verdict with the recomputed verdict only compares once the key is frozen. Commit `37bcd0c`.
- **P2, quantified advice** (framing validated on 27 October 2026: "suggestions validated", Q1 to Q8; coded on 27 October 2026, model **V6.26.0**, key `verdict.advice`, `validation.verify`):
  - **target**: `load_ceiling` for a resource (state OK), the value at 1 as a second figure; 1 for a requirement; advice on the NOK **and** the ALERT;
  - **linear resource** (energy, S time, Ku time) of a face above its target by ΔL: an element (search, confirmation, tracking bracket, burn-through) with a share s > ΔL keeps the fraction f = 1 − ΔL/s of its load; laws: **search** load'/load = (R'/R)⁴ · SNR_req(q')/SNR_req(q) · RR/RR', q = v_close_max · RR / R (**the range of a volume is the "worst-case" range**, rule recalled by the user on 27 October 2026: an object missed at the start of a cycle must still be detected at R, the looks that count are spaced by v · RR beyond R; for 20 km/s and an RR of 20 s, a volume at 500 km must ensure detection between 500 and 900 km; this is the cumulative criterion of step 2.3, `detection.required_snr_db`, here on the main waveform of the volume), R' and RR' solved by bisection, no revisit lever when a longer revisit gives no relief (RR of the minimum in a note); the simple 1/RR law, validated first (Q3), was **refuted by the verification** (see the trials) and replaced with the user's agreement; RCS' = RCS / f (threat assumption, q unchanged); tracking n' = n f, T' = T / f, accuracy of the limiting factor (ANG: zone, RNG, DOP) / √f; emission time taken as energy-limited (same laws); values rounded to 3 digits on the side that gives relief; the **3 largest elements alone**, plus a **uniform relaxation** (same factor on the revisits and periods of the whole face); confirmation alternatives (exact, step 3.2); operator ceiling `face_elec_mw` of a capped face (need / load ceiling, within the limit of the feeder); burn-through withdrawn;
  - **energy**: when the 8 MW are enough, the allocation is pro rata to the needs, the load of each face is that of the ship (need / 8 MW): the advice is given **once, on the ship energy** (share of an element = its total draw / 8 MW); a capped face weighs its own draw against its ceiling;
  - **several resources of a face in default** (Q8): the advice targets the highest one and checks the other linear resources by the same law (`others_left`);
  - **stepped resources** (beams, computation, memory bandwidth, storage) and **heat** (Q6): uniform proportional factor on the revisits, flagged as approximate; the static part of the computation power is removed (no lever if it alone exceeds the target); the **per-look peaks** (TRSA link, processor input, memory buffers) depend on the waveforms (band, beams per look), not on the revisits: no revisit lever, note only (found in the trial);
  - **no element is enough** (for example a load made mostly of always-on consumption): a "no lever" entry gives the variable part and the fixed part (found in the trial);
  - **requirement in default** (Q5): short range → `short_tol` raised to the short fraction (exact), and range lowered to that of the whole angle brackets that are short (if a bracket is; otherwise the short positions are isolated directions, sky or clutter, with no range lever); confirmation P → `confirm_p_min` at the value reached; latency → `latency_max_s` at the latency reached; tracking period → the longest one that can be held; tracking range → tracks within the Ku range; power tier served in part → revisit or tracks that can be held by the distribution;
  - **verification** (Q7): `verify()` recomputes the mission with the changes of one piece of advice; if the estimate holds, geometric bisection between the current values and the estimate (`tool.validation.verify_bisections` = 6 recalculations, D) for the smallest relaxation that holds; otherwise the change is first doubled at most twice; holds = the constraint of the advice at its target or below (absent counts as held); the verified figure is the one that counts; `python -m radar.plan.validation <mission> [--verify n] [rapport.json]` and "Verify the selected advice" button of the Results tab (execution thread in the background);
- **States renamed**: "KO" becomes **"NOK"** everywhere (code, interface, documents; request from the user, 27 October 2026).
  - **Verification: a relaxation only holds if it adds no other NOK constraint** (found in the trial: a very long revisit made the sector's plan fail, which lowered the energy); after doubling, the bisection restarts from the last failed step.
  - End-to-end trials (`mission_veille500`, `load_ceiling` lowered to 0.2 to create alerts, test mission values, not a performance; one mission recalculation ≈ 28 s on the laptop): ship energy 31.2 % for a target of 20 %. **RR lever of VEILLE_KV** (25 km/s, RR 20 s, 500 km: q = 1) estimated by 1/RR at 33.8 s: **does not hold**, the energy rises to 58.9 % (33.8 s), 142.7 % (57 s); the corrected law no longer proposes a revisit lever (load minimum around 21 s). **Range lever**: 438 km by R⁴ (optimistic), **403 km verified** (8 recalculations, 185 s), 381 km by the corrected law (cautious).
  - Even pass: cost table regenerated (parameter added), N3, impact report and refreeze of the frozen values (key `verdict` added on each mission): **N3 34.8 min, 238 tests passed**, only the 9 frozen-value tests failed before the refreeze; 9 values change, one per mission (the added key), no other; `model.json` kept (last-digit noise of the laptop); journal `tests/snapshots/JOURNAL.md`. The frozen-verdict test compares the constraints by identifier and the pieces of advice without their number (the frozen values keep their keys sorted, the order of the rows is only presentation).
- **P3, redundancies and overlaps** (framing validated on 27 October 2026: "suggestions validated", V1 to V8; coded on 27 October 2026, model **V6.27.0**, information only, the plan does not change):
  - **V1 plans**: the test "the plan of A holds the need of B" (`radar/plan/redundancy.py`) is done **at the end of the calculation, with the retained plans** (frequency, waveforms per scan-angle bracket, pulse scale, Pfa, after the global optimiser); a sector without a plan is planned alone, at the reference power. The worst-case range rule applies (revisit of A, target and range of B, cumulative criterion). Output `redundancy` of the calculation, taken over in `verdict.redundancy` with the cost of the redundant sector per face.
  - **V2 thresholds**: `cover_full` 0.995 and `cover_min` 0.01 kept (`[tool.redundancy]`).
  - **V3 advice**: a face resource (energy, S time) in ALERT or NOK first receives the relief (total redundancy) or the cutting (pieces in boxes) of a redundant sector that weighs on it (kind `redundancy`, "specification kept"; gain = share of the sector in the load × share of its need held, an estimate for a cutting); `verify()` applies the relief or the pieces and recomputes.
  - **V4 cost on the neighbour** (`optimizer.face_overlap`): cost of a position of the sector's plan at the scan angle seen from the neighbour (exact where the plan has this bracket; beyond, waveform of the nearest bracket, range scaled by `range_at()` between the two angles, pulse scale (R / r)⁴ and `PositionCosts`, unreachable beyond the full pulse), position density of the neighbour (w dΩ / cell); blinding by the sky is left aside.
  - **V5, V6**: S search only; scan limit of the band at the frequency of the sector's plan.
  - **V7**: `verdict.overlap` per face and neighbour: solid angle of the zone (and the reachable share), S time and energy of the face in the zone and on the neighbour, margin of the neighbour up to `load_ceiling` (S time; energy of the face if it is capped, otherwise of the ship), share that can be taken over and gain; one line of advice (kind `overlap`, with no change: the zones of responsibility remain those of the plan, in-flight reallocation is in phase 6).
  - **V8**: keys `verdict.redundancy` and `verdict.overlap`, lines of the text report, "redundancies and overlaps" table of the Results tab.
  - Trials (test mission values, not a performance): `mission_veille500` (500 km, 25 km/s), each face sees 0.97 sr of its neighbour's zone, 0.90 sr reachable: the S time there goes from 1.06 % to 2.93 % on the neighbour (larger scan angle) and the energy from 0.12 to 0.36 MW; takeover possible in time, but the ship energy rises by 3 %. `mission_redundancy_demo`: A1_TRIM entirely held by B1_TRIM, B1_TRIM held at 50 % by A1_TRIM (mutual case, either one is enough), B5_LONG entirely held by A5_SHORT. Calculation time: 70 s and 41 s on the laptop. **N2 (28.9 min)**: 237 tests passed; only the frozen-verdict test failed on the two added keys (intermediate pass, frozen values not refrozen): it now compares the frozen keys, the new ones will be compared at the refreeze of P4.
- **Closure of the step** (27 October 2026): P4 being withdrawn, the refreeze is done after P3. Cost table regenerated (fingerprint only), **N3 34.3 min on the desktop, 241 tests passed**, only the 9 frozen-value tests failed; 66 values change, all of them additions (`redundancy`, `face_overlap` per sector, `verdict.redundancy`, `verdict.overlap`); the rest differs only by the last-digit noise between the laptop and the desktop (at most 5.7·10⁻¹¹ in relative terms); journal `tests/snapshots/JOURNAL.md`. **Step 5.3 closed.**

### Step 5.4: discrete-event Monte-Carlo simulation (framing validated on 27 October 2026)

**Purpose**: the mission preparation model is analytical (means, quantiles, perfect interleaving). Step 5.4 **plays the mission by random draws** for the computed plan and the mission's navigation snapshot, and says where the analytical model is optimistic. It is the final arbiter of the statistical budget; the event engine then serves as the basis of the phase 6 simulator.

**Out of scope** (user, 27 October 2026): **dense scene** (masking by the range and Doppler sidelobes and by phase noise, CA, OS, GO CFAR polluted by neighbouring objects) → **phase 6**, because the effect only matters in the scenario's clusters; **reflections on the structure** (Sun, Earth, returned emission) → **outside the model**, potential future development (deterministic calculation, not a random draw).

**Framing validated** ("apply the proposals", 27 October 2026):

| Question | Decision |
|---|---|
| A1 quantities | worst-case cumulative Pd per sector; false alarms per revisit and per second against `fa_per_rr`; confirmation P and latency against `confirm_p_min` and `latency_max_s`; track initiation and loss per update against `p_loss_max`; scheduler: latencies at the 95 % quantile, late updates, interleaving losses |
| A2 triggering | on request only (`python -m radar.plan.montecarlo <mission>`, button of the Results tab), never in the normal calculation |
| A3 verdict | requirement not held (upper bound of the interval below the requirement): NOK "according to Monte-Carlo"; requirement held but analytical value outside the interval on the optimistic side: ALERT "optimistic model"; the plan never changes |
| A4 `load_ceiling` | maximum load that holds latencies and updates, **proposed** without being applied (D, changes only with the user's agreement) |
| A5 faces | one timeline per face and per band; energy of the 8 MW at the mean distribution of 5.2 |
| B1 engine | `radar/plan/montecarlo.py`, queue of timestamped events, task classes and rules of the 4.3 timeline, scan order of 4.3 bis; reused in phase 6 |
| B2 duration of a draw | crossing of the worst-case range window by the test target + warm-up of 2 revisits; `horizon_max_s` 600 s **for the scheduler timeline only** (revised on 27 October 2026 at the M1 trial: the test targets count all the looks above `pd_look_floor`) |
| B3 SNR of a look | read in the plan (SNR(R)·(R/r)⁴ and losses of the position), no RF recalculation |
| B4 position losses | drawn: position in the beam, in the range cell and in the Doppler filter |
| B5 fluctuation | Swerling drawn (SW1/3 constant over a look, SW2/4 pulse to pulse); between looks, same value if Δt < T₀, new one otherwise; agility draws of the model |
| B6 detection | test statistic drawn exactly (χ² law) against the threshold of the plan's Pfa (checks the Shnidman fit); CFAR in homogeneous noise |
| B7 false alarms | number per look drawn (binomial law, real cells of step 2.2); each one triggers a P2 confirmation that consumes time and fails with the confirmation Pfa |
| B8 eclipse | echo falling in a common emission slot lost (drawn) |
| B9 pauses | storage (4.1) and cold plate (4.2) rules of the 4.3 timeline |
| C1 populations | (i) test targets, one per draw and per sector (cumulative Pd, confirmation); (ii) background load at sizing: n tracks per bracket maintained + false alarms |
| C2 direction | uniform in solid angle in the volume, masked positions excluded |
| C3 entry | at R + v·RR, uniform scan phase, radial trajectory at constant speed |
| C4 speed | `v_close_max`; option `v_draw` = "uniform" between `v_close_min` and `v_close_max` |
| C5 manoeuvre | none in search; Singer in tracking |
| C6 values | those of the sector, otherwise of the class (rule of 5.3); frontal RCS, aspect over time in phase 6 |
| D1 chain | detection → confirmation (mode of the plan) → initiation (criterion 3.3) → updates at the bracket's period → loss according to the misses rule of 3.3 |
| D2 filter | (a) success or miss per update, pointing error drawn from the Singer stationary covariance; full Kalman and accuracies in phase 6 |
| D3 association | perfect |
| D4 update SNR | Ku plan at the track's range, track placed uniformly within the range of its bracket |
| D5 discrimination | outside the Monte-Carlo (phase 6) |
| G1 seed | `seed` 1, written in the output; same seed, same result |
| G2 draws | 200 to 5 000 test targets per sector, stop at a half-width of 0.01 at 95 % (`n_min` 200, `n_max` 5000, `ci_tol` 0.01) |
| G3 intervals | Wilson at 95 % (`ci_level` 0.95); Poisson for the false alarm counts |
| G4 rare events | Pfa checked by the number of false alarms over all the visited cells |
| G5 calculation time | no budget, measured and reported; parallel per sector and per face |
| H1 key | `montecarlo` in the result when the calculation is run; lines added to the verdict, source "MC" |
| H2 table | quantity, analytical, Monte-Carlo, interval, requirement, state |
| H3 presentation | text report, table and button of the Results tab (final interface in 5.5) |
| H4 tests | reproducibility, single look against Shnidman, false alarm count against Pfa, small mission with a fixed seed in the frozen values |
| H5 version | model V6.28.0 |

Settings in `[tool.montecarlo]` (status D): `seed` 1, `n_min` 200, `n_max` 5000, `ci_tol` 0.01, `ci_level` 0.95, `horizon_max_s` 600, `warmup_revisits` 2, `v_draw` "max".

**Breakdown**: M1 engine and test targets (B, C), cumulative Pd; M2 false alarms, confirmation, scheduler latencies, drawn eclipse; M3 tracking (D); M4 verdict, `load_ceiling` proposal, report and interface; M5 impact, N3, refreeze, documents. N2 on the intermediate passes, N3 and refreeze at the end of the step, each test on the user's agreement.

- **M1, search test targets** (coded on 27 October 2026, model **V6.28.0**, `radar/plan/montecarlo.py`, `python -m radar.plan.montecarlo <mission> [résultat.json]`):
  - **plan**: `optimizer.run(keep_plans=True)` keeps the plan of each sector (`_plan`, Python objects, absent from a normal calculation, whose outputs do not change), with the full-pulse range and the number of positions of each 1° bracket;
  - **SNR of a look read in the plan** (B3): mean SNR before the position losses at the requirement range = required SNR of the bracket (cumulative criterion, law of the positions, same calculation as the optimiser) + 40 log₁₀(range reached / R), range reached = full-pulse range × `pulse_scale`^(1/4) (sky, jammers and mean eclipse included, as in the plan); between looks, law in (R / r)⁴ (noise); a sector with a self-protection jammer is flagged (burn-through goes as 1 / r²); a bracket limited by a surface takes its distance as the requirement range;
  - **test target** (C1 to C6): bracket drawn pro rata to its positions, looks at R (1 + (k + φ) q), q = v · RR / R, φ uniform, v = `v_close_max` (or uniform, `v_draw`);
  - **drawn position** (B4): a uniform point in the cell of the emission lattice, **fixed during the target's life**, seen through the lattice shifts from one frame to the next (step 4.3 bis, cycle of `n_shifts`): emission offset = the point brought back into the shifted cell, reception offset = this offset brought back into the reception lattice of the pointing; Doppler folding and offset from the velocity filter fixed per target; range folding drawn at each look; a partition (sub-aperture) draws its emission loss at each look (flagged). **The analytical model, for its part, averages each position loss independently from one look to the next: the gap is what M1 measures**;
  - **fluctuation** (B5): Gamma power of the look's shape, same draw between looks if RR < T₀; **decision** (B6): statistic drawn exactly (non-central χ²) against the threshold of the bracket's Pfa;
  - **stop** (G1 to G3): seed per sector, batches of `batch` targets, stop between `n_min` and `n_max` when the Wilson half-width falls below `ci_tol`; the looks whose mean Pd stays below `pd_look_floor` are not drawn, **all the others count, with no time bound**, as in the analytical criterion (decision of the user, 27 October 2026: in the trial, `horizon_max_s` = 600 s left only 5 looks at a revisit of 120 s and cut the worst-case range window of slow and distant targets, hence a false NOK; `horizon_max_s` now only bounds the scheduler timeline in M2); a safety bound of 20 000 looks is flagged if it cuts;
  - **state per sector** (A3, on the positions within range): NOK if the upper bound of the interval is below the requested Pd; ALERT if the analytical Pd exceeds the upper bound (optimistic model); OK otherwise. The Pd over all the positions (short range included) is given separately;
  - **deviation from framing B1, to be flagged**: in M1 the looks of a target are periodic (exact RR, no scheduler), they are drawn in a block (vectorised); the queue of timestamped events comes with M2, when the scheduler makes the look instants random;
  - tests: reduction into the hexagonal cell, Wilson interval, single look against the exact law (SW0, SW1), reproducibility and agreement with the analytical criterion when the losses are drawn independently.
  - Trial (`mission_veille500`, test mission values, not a performance; 46 s of which 0.1 to 0.4 s of Monte-Carlo per sector): losses drawn independently (analytical assumption), the Monte-Carlo recovers 0.9 (CONE_D1 0.898 [0.888 ; 0.908], VEILLE_KV 0.902); fixed position per target: **CONE_D1 to D4 0.922 to 0.929** (8 000 km, RR 120 s, 5 km/s, q = 0.075: the analytical model is **cautious**, the target passes again close to the centre of a beam as the lattice shifts), **VEILLE_KV 0.907** [0.897 ; 0.916] (q = 1: no gap); all OK.
  - **N2 (12.3 min)**: 240 tests passed; two failures corrected and then rerun alone: cost table out of date (regenerated, fingerprint only) and `tool.montecarlo` parameters read by no module imported by the test (the test now imports `radar.plan.montecarlo`; `warmup_revisits` read from M1 on, used in M2).

- **M2, false alarms, confirmation, timelines, eclipse** (framing M2-1 to M2-9 validated on 27 October 2026; coded on 27 October 2026, model **V6.29.0**, `radar/plan/montecarlo.py`):
  - **eclipse** (M2-6): the plan's mean eclipse loss (last coupling of the global optimiser) is given back to the SNR, each echo is lost entirely with the share of the common S slots of the final scheduler;
  - **confirmation** (M2-4): for each test target detected within range, angle error per axis = bias + K q / √SNR × N(0, 1) (Ku), SNR = signal of the S look that detected; looks of the retained mode (KU1+7, KU7, S2 with its pointed S touch) decided exactly at the drawn gain and power, a single power draw for the looks within T₀; the Ku looks keep the plan's margin (detection at the design SNR, like 3.2);
  - **timelines** (M2-1, M2-2, M2-5, M2-7): event queue per face and per band, classes and rule of `scheduler._classes` (priority, deadline, no pre-emption, recharge pauses); confirmations coming from the false alarms drawn per pointing (Poisson of the analytical mean, M2-3) and from the true detections; `n_rep` = 10 timelines per face (D), counted window of the 10 longest revisits of the face, at most `horizon_max_s`, after `warmup_revisits`; latency of a true detection = waits + services of its confirmation tasks + round trips + processing;
  - **states** (M2-8, revised after the trials, user, 27 October 2026): NOK or ALERT on the cumulative Pd, the confirmation P, the latency and the late updates; **the false alarms per revisit and the mean waits per class are information** (false alarms drawn according to the analytical mean: the Monte-Carlo cannot contradict it; waits of the order of a microsecond);
  - tests: Poisson and quantile intervals, service rule identical to 4.3, drawn confirmation that recovers the analytical success when it is given its assumptions (detected SNR at the design quantiles, independent looks);
  - **trials** (test mission values, not a performance; 54 s for `mission_veille500`, 201 s for `mission_synthetic_mix`): drawn confirmation P 0.88 to 0.90 (CONE, FWD) and 0.95 to 0.96 (VEILLE_KV, KV, SHIPW) against 0.98 analytical: **NOK according to Monte-Carlo**; cumulative Pd with the drawn eclipse VEILLE_KV 0.907 → 0.873 and KV 0.886 (**NOK**), CONE little affected (many looks); latencies from 7 ms to 0.1 s for requirements of 2 to 160 s, no late update out of 39 000; analytical false alarms 10.1 to 10.6 per revisit for `fa_per_rr` = 10 (open point);
  - **Referral from 5.4 (M2, user, 27 October 2026): return to 3.2.** The Monte-Carlo shows the analytical confirmation model to be **optimistic**: drawn confirmation P 0.88 to 0.96 against 0.98 analytical (= `confirm_p_min`) on the test missions. Two causes: (a) the Ku looks of a confirmation leave within less than T₀ (round trip 3 to 53 ms, Ku T₀ 0.2 s) and see the same target power, the analytical model takes them as independent (0.98 → 0.95); (b) the cumulative detection happens at the SNR of the first look that crosses the threshold, lower than the assumed design SNR (median 15 dB against 20 dB on a single-pulse search), hence a larger angle error (0.95 → 0.89). **Eclipse** (with 5.2): below `scheduler.eclipse_flag_db` the plan counts no loss, and above it counts it as a mean SNR loss; an eclipsed echo is lost entirely, which costs up to 3.4 points of cumulative Pd to the sectors with few useful looks (q ≈ 1). To be handled: confirmation law with the correlation of the looks within T₀ and the law of the SNR at cumulative detection; eclipse drawn as an echo loss in the criterion.
  - Tests: the 7 Monte-Carlo tests alone (N2 and full suite at the next code pass, user, 27 October 2026).

- **M3, tracking with the drawn Kalman** (option A, D2 (b): the filter runs; T1 to T11 validated on 27 October 2026; coded on 27 October 2026, model **V6.30.0**):
  - per active tracking bracket, `tracks_per_bracket` = 2 000 tracks of `updates_per_track` = 200 looks (D), each at one of the 8 ranges of the bracket, with the budget's update look (`tracking.KEEP_MC_OBJECTS` keeps states and looks, on request); true target: Singer manoeuvre on 3 axes; filter: the Singer Kalman of 3.3 running; each look decided at the real pointing error (prediction − truth + navigation), real Ku pattern or group of 7 beams, foldings, fluctuation renewed every T₀, Ku eclipse; measurement at the accuracy of the drawn SNR (floors in quadrature); loss after `n_miss_lost` consecutive misses; range fixed during the track's life (T8);
  - **first trial** (`mission_synthetic_mix`, initiation at the bracket's period like 3.3): 98.5 % of the initiations lost (first look pointed at 9.5 beamwidths, see the referral of 3.3); on the rare surviving tracks, loss 1.2·10⁻² per update (analytical 1.2·10⁻³) and RMS accuracies 20 to 30 % above the requirements (KV/0);
  - **decisions of the user** (27 October 2026): (1) referral to 3.3; (2) **initiation as fast as possible** in the Monte-Carlo: each interval is the longest one that keeps the predicted pointing error (1 σ per axis, navigation included) below `init_pointing_max_hpbw` = **0.3 beamwidth** (D), between round trip + processing and the bracket's period, with the budget's look sized for this pointing; (3) **two populations** per bracket: tracks started in the filter's steady state (filtered covariance; loss per update and accuracies of the established tracks) and tracks born from the confirmation hand-over (established share, looks and duration until the established track, tracks lost during initiation);
  - states (T10): NOK if the lower bound of the loss exceeds `p_loss_max` or if an RMS accuracy exceeds its requirement (beyond `ci_tol`); ALERT if the analytical loss is below the interval or if the analytical model counts fewer initiation looks than the draw;
  - test: the batch Kalman recovers the steady-state predicted covariance of `trackmodel.TrackState` (5 %).
  - **second trial** (`mission_synthetic_mix`, initiation as fast as possible, two populations; 3 min 26 s): **established tracks** KV/0 loss 1.39·10⁻² [1.35 ; 1.42]·10⁻² per update (analytical 1.2·10⁻³, `p_loss_max` 10⁻²), RMS accuracies angle +33 %, range +19 %, velocity +14 % above the requirements; KV/1 loss 8.9·10⁻², range ×2.2: **NOK**. Breakdown on KV/0: analytical Pd 0.90, pointing 0.162 beamwidth, loss 1.4·10⁻³; Monte-Carlo with fixed measurement accuracy Pd 0.888, pointing 0.175, loss 4.8·10⁻³ (misses absent from the analytical steady-state covariance, correlated misses); accuracy following the drawn SNR Pd 0.860, pointing 0.208, loss 1.4·10⁻² (accuracy at fluctuating SNR); Ku eclipse negligible. **Initiation**: 19.9 % (KV/0) and 50.8 % (KV/1) of established tracks, 22 and 44 looks, 7.4 and 3.0 s;
  - **diagnosis of the initiation**: the initiation look exists (single look, +3.5 dB) and the pointing follows the setpoint (0.30 to 0.33 beamwidth; intervals from 1 ms to 0.65 s, median 30 ms); causes: (1) the "established track" criterion of 3.3 (predicted error at the period ≤ 1.1 × the zone) fails on 96 to 99 % of the steps, the real accuracy itself being above the requirement; (2) the fast looks fall within T₀ (0.2 s) and see the same fade: Pd 0.80 to 0.83 per look and three misses in a few milliseconds;
  - **decisions of the user** (27 October 2026): **A (b)** in the Monte-Carlo, the track is established when its covariance reaches, within 10 %, the accuracy that the filter really holds in steady state (the lack of accuracy remains flagged by the established tracks); **B**: the decorrelation of the initiation looks is first a radar rule, to be put in 3.3 **before** the Monte-Carlo: **Ku frequency hopping from one look to the next** (step ≥ c / 2L), **fallback** to a wait of T₀ after a miss where hopping is impossible; the Monte-Carlo will then take it over (I7). The M3 code keeps diagnostic counters (Pd and pointing of the initiation looks, criteria not reached, look type) and an option with fixed measurement accuracy (`snr_scaled`).

### Return to step 3.3 from 5.4: fast initiation (27 October 2026)

**Origin**: the Monte-Carlo of 5.4 (M3) showed that initiation at the bracket's period is infeasible for the fast classes (first look pointed at 9.5 Ku beamwidths, 98.5 % of the initiations lost), then, with an initiation as fast as possible, that looks spaced by a few milliseconds fall within T₀ and see the same fade (three misses in a few ms). The user asked for the decorrelation to be settled in 3.3 **before** resuming the Monte-Carlo.

**Drawbacks examined** (question from the user): frequency hopping requires several free Ku channels (core band of 600 MHz, exclusions), avoids the 5th harmonic of the S search, overestimates the decorrelation for a dominant reflector (SW3/4), requires calibration tables per frequency and a fast synthesiser, widens the spectral footprint; the fallback (wait of T₀) slows down the initiation and lets the pointing error grow.

**Framing validated** ("yes, retain H1 to H11"):

| Question | Decision |
|---|---|
| H1 frequencies | centres of the Ku grid spaced by at least c / 2L (rounded up, 10 MHz), look within the core band, outside the exclusions and outside the Ku bands of the 5th harmonic of the sector's S search; N_f their number (1 if the length is unknown) |
| H2 use | the initiation looks rotate over the N_f frequencies; N_f ≥ `n_miss_lost`: independent misses; N_f = 2: the look that returns to a missed frequency within T₀ is correlated (same target power) |
| H3 fallback | N_f = 1: after a miss, the next look waits at least T₀; the pointing error grows during the wait |
| H4 Pd | `pd_update` at the pointing law of 0.3 beamwidth; after a miss, decreases with the growth of the error (like B6) |
| H5 loss | Markov chain on the consecutive misses; a lost initiation is restarted (1 / (1 − p) attempts), cost and duration added |
| H6 first look | as soon as the confirmation (round trip) |
| H7 thresholds | no new parameter: alert if the duration until the established track exceeds the sector's latency requirement, or if the loss exceeds `p_loss_max` |
| H8 parameter | `init_pointing_max_hpbw` = 0.3 moves into `tracking.*` (radar rule, D) |
| H9 outputs | `init_looks` (expectation), `init_time_s`, `init_loss_prob`, `init_freqs`, `init_mode`; initiation energy, Ku time and heat recomputed |
| H10 Monte-Carlo | M3 takes over the rule (hopping: one target power per frequency; wait of T₀ as fallback) and criterion A (b); N3 and refreeze at the end of the pass; model V6.31.0 |
| H11 note | optimistic decorrelation for a dominant reflector (SW3/4): open point, with the variability of the RCS per class |

**Code** (model **V6.31.0**): `trackmodel.fast_initiation`, `coast_from`, `init_chain`; `tracking.init_hop_freqs`, `_miss_given_miss` (E[(1 − p(g))²] / E[1 − p(g)] over 64 quantiles of the look's Gamma law, independent position losses), `_fast_initiation_cost` (replaces `_initiation_cost`, deleted); duration and loss alerts in the sector's flags; Monte-Carlo: current frequency per track, power per frequency renewed every T₀, wait of T₀ as fallback, criterion A (b) from the steady-state population. Tests: initiation chain, as-fast-as-possible sequence, hopping frequencies. Not yet run.

**S harmonic** (decision of the user, 27 October 2026, after the trial): the exclusion of the 5th harmonic bands added to H1 is **withdrawn**; the harmonic remains a time rule (step 3.2: the face's Ku looks avoid the S slots). Trial: KV gets 9 and 6 hopping frequencies, established share per attempt 50.9 % and 60.8 % (against 28.9 % and 51.8 % with the wait of T₀), still 21 to 37 looks and 2 to 6 s, against 2 to 3 looks and less than 0.7 s in the analytical model.

**Diagnosis of the Pd of the initiation looks** (27 October 2026): same Gaussian pointing law, without filter: update look at 0.16 beamwidth, analytical Pd 0.900, drawn 0.897; initiation look at 0.30 beamwidth, analytical 0.900, drawn **0.874** (the quantile law flattens the tail of the large pointing losses, about 4 dB on average at 0.3 beamwidth), 0.959 without fluctuation: a single pulse on a quasi Swerling 1 target (shape 1.2) is fragile; in the full simulation, with the real pointing, 0.80.

**How to make solid track initiations** (question from the user): proposed levers A (initiation looks of a few agile pulses), B (more demanding initiation Pd, and accuracy held on most looks), C (a priori transverse velocity per class), D (M-out-of-N rule and local search over the uncertainty ellipse instead of abandonment), E (widened emission beam for the first looks), F (transverse velocity estimated first in S band). Recommended: A + B as a base, C for the classes that aim at the ship, D as a safety net.

**Levers coded** (decision of the user, 27 October 2026; model V6.31.0):
- **B**: `tracking.pd_init` = **0.99** (D, proposed for the trial, to be adjusted); the initiation look is sized for this Pd at its pointing law (`tracking._init_state`); the "accuracy held on 90 to 95 % of the looks" part is **not** coded;
- **A**: no imposed number of pulses; the cheapest look that holds 0.99 on a fluctuating target is a non-coherent frequency-agile train from the existing Ku space (2 to 64 pulses);
- **C**: class and sector key `init_vt_sigma_mps` (transverse velocity at 1 σ per axis at the track's birth; 0 = `init_vel_sigma_frac` × `v_close`); **RV = 1 000 m/s** (D, the user's value for the trial, to be adjusted); `trackmodel.init_vt_sigma`, used by the analytical model and the Monte-Carlo.

**Trials** (`mission_synthetic_mix`, KV sector of generic class; C tried on a copy of the mission where KV receives `init_vt_sigma_mps` = 1 000, the test mission is not modified):

| KV bracket | Hopping alone | A + B | A + B + C |
|---|---|---|---|
| 0 to 250 km: established share per attempt | 50.9 % | 63.1 % | **75.8 %** |
| looks / duration | 21.6 / 6.0 s | 23.3 / 6.3 s | 15.3 / 6.2 s |
| 250 to 500 km: established share per attempt | 60.8 % | 95.1 % | **97.5 %** |
| looks / duration | 36.5 / 2.2 s | 43.4 / 2.3 s | 17.8 / 2.3 s |

Analytical with A + B + C: 2 and 1 look, 1.2 and 0.8 s, loss per attempt of the order of 10⁻⁶ to 10⁻⁵. The established tracks do not change (NOK: loss per update ×12, accuracies above the requirements). The duration in the Monte-Carlo (2 to 6 s) comes mostly from criterion A (b): the filter takes several periods to reach, within 10 %, the accuracy that it holds in steady state.

### Chain requirement and feedback on 3.2 and 3.3 (27 October 2026, evening)

**Requirement of the user**: "missing a track initiation is unacceptable"; a real object must almost never be left without a track because of a failure of the chain **first detection > confirmation > established track**: `tracking.p_track_fail_max` = **10⁻³** (V), split by `tracking.chain_split` = 0.5 (D): 5·10⁻⁴ for confirmation, the rest for initiation. A "track chain failure" requirement line in the verdict (confirmation × (1 − initiation loss of the bracket where the tracks are born)); chain drawn in the Monte-Carlo (`montecarlo.track_chain`).

**Impact of `pd_init`** (sweep, KV): 0.90 / 0.95 / 0.99 / 0.999 → KV/0 65 / 71 / 76 / 80 % of tracks established per trial (single look, then a train of 4 agile pulses, 4.5 to 15.7 J per initiation), KV/1 83 / 92 / 99.5 / 100 % (229 to 765 J); mean energy negligible (about 3 W for 0.006 initiation per second): **0.99 retained**.

**Lever D, local search** (D1 to D9 retained): from the first miss of an initiation, a hexagonal group covering `init_research_sigmas` = 3 σ of the predicted error, at most `init_research_max_beams` = 37 beams, each beam sized for `pd_research` = 0.999; loss after `init_research_attempts` = 4 searches without detection (2 at first, raised to 4 after the trial); initiation look narrower in band when it gives more hopping frequencies (`tracking.init_look`, `ku_look(bw_max_mhz)`). Diagnosis: the remaining losses occurred at the **vertex of a cell** (s / √3 = 0.81 lobe), the target staying there at each search re-centred on the same prediction; correction: lattice shifted by **0, +(a + b)/3, −(a + b)/3** from one attempt to the next (+2/3 put the beam in the second ring) and **one beam kept on the estimate** for the shifted attempts (the shifted lattice leaves the estimate on a vertex): KV/0 0 loss out of 5 877 initiations, KV/1 1 out of 16 870.

**Feedback on 3.2, confirmation** (K1 to K11 retained):

| Question | Decision |
|---|---|
| K1 | Ku frequency hopping between the looks of a confirmation (Monte-Carlo; the analytical model already assumed them independent) |
| K2 | SNR of the detection that triggers the confirmation: distribution of the **first** detection of the cumulative criterion (`first_detection_snr_quantiles`), instead of the design SNR at Pd 0.9 (median 12 dB against 21 dB for a slow, distant target, q = 0.075) |
| K3, K9 (a) | confirmation attempts, from `confirm_attempts` = 2 to `confirm_attempts_max` = 3 (D), the smallest number that reaches `confirm_p_min`, with the same angle error (the same S detection) |
| K4 | a false alarm pays all the attempts (confirmation load of the false alarms roughly doubled) |
| K5 | `confirm_p_min` by default = 1 − `chain_split` × `p_track_fail_max` = **0.9995** (`confirmation.p_min` = 0.98, V, removed with the user's agreement) |
| K6 | the latency at the 95 % quantile counts the second attempt when more than 5 % of the first ones fail |
| K9 (b) | `margin_db_max` 12 → 15 dB |
| K9 (c′) | sequential groups of 19 and 37 beams (proposal (c), a Ku "angle refinement" look, was withdrawn: a look that does not detect refines nothing); a sequential group forms only one receive beam at a time (`compute._cluster_beams` corrected: the name "sequential x37" was counted as 37 simultaneous beams and made the mission NOK on the Ku beams of F1) |
| K10 | S2 discrepancy of SHIPW: gone with these settings (to be confirmed at 10⁵) |
| K11 | group shifted 0, +1/3, −1/3 from one attempt to the next, central look of KU1+7 kept on the estimate (a first version also shifted the central look: KV margin rose to 12.2 dB, corrected) |

**Trials** (copy of `mission_synthetic_mix`, KV at `init_vt_sigma_mps` = 1 000; test values, not a performance): analytical confirmation FWD KU1+7 group of 37 beams, 3.3 dB; KV KU1+7, 5.4 dB (6.7 dB at first); SHIPW KU7, 5.0 dB; Monte-Carlo 1.000 [0.999; 1] on all three (about 3 000 detections: 5·10⁻⁴ not yet verifiable); confirmation load of the order of 10⁻⁵ of the face; analytical verdict of the mission OK (S beams of F3 at 30 %). KV chain measured at 3.6·10⁻³ [2.8; 5.7]·10⁻³ **before** the last fix of the search; after it, initiation at 0 and 1 loss out of 5 877 and 16 870 (full trial of the chain to be redone when resuming).

**Fixes of the Monte-Carlo**: target power drawn with the fluctuation shape of the look actually made (the agile initiation trains were drawn with the shape of a single pulse); diagnostic counters (Pd and pointing of the initiation looks, criteria not reached, initiation losses with the uncertainty, the real error and the looks made).

**Still open**: established tracks NOK (loss per update 12 times the analytical value, accuracies above the requirements: accuracy at fluctuating SNR, misses absent from the steady-state covariance); KV search Pd with the eclipse drawn (0.886); validation at 10⁵ chains; H11 (optimistic decorrelation for a dominant reflector); K11 shift not applied to the S2 mode of the analytical model (attempts assumed independent with equal error).

### Feedback on 3.2, 3.3 and 5.2 from 5.4, and robustness test (28 October 2026, model V6.33.0)

**Full trial of the chain** (copy of `mission_synthetic_mix`, KV at `init_vt_sigma_mps` = 1 000; test values, not a performance; 6.6 min on the laptop): confirmation 1.000 on all three sectors; KV chain **1.84·10⁻³** [1.30; 3.70]·10⁻³ (NOK), initiation 14 losses out of 5 875 (KV/0) and 31 out of 16 816 (KV/1); KV search Pd 0.886 (NOK, eclipse drawn); established tracks NOK. The validation at 10⁵ is not launched (the lower bound is already above the requirement; 3 to 5 h on the laptop).

**Monte-Carlo defect found by diagnosis**: the 45 lost initiations were all lost at the 5th look (first look and 4 failed searches), within the first 16 milliseconds, with a NaN pointing error. Cause: in confirmation with several attempts (KU1+7, KU7), the SNR passed on to the track was that of the **last** attempt, NaN for a detection confirmed at an earlier attempt and then missed at the last one (0.20 % of the KV hand-overs, exactly the loss rate); the track was born with a NaN covariance. Fixed in `ConfirmSpec.draw`: **0 initiation loss** out of 5 800 and 16 800; KV chain 0 [0; 1.3·10⁻³]. The measurements of the day before (0 and 1 loss) came from a diagnostic that did not go through this path.

**Recommendations validated by the user** ("validé, go", then "validé, go sur les trois points"):

| Point | Decision and code |
|---|---|
| 1. Accuracy at fluctuating SNR (feedback on 3.3) | the accuracies of each update look are held at the fluctuating SNR: κ = E[SNR_ref / SNR, given detection] (pointing, position losses and fluctuation drawn as in the Monte-Carlo, each draw weighted by its exact Pd, fixed seed: `montecarlo.accuracy_kappa`); the noise share to reach at the mean SNR becomes (allowed² − floor²) / κ (`TrackState.with_kappa`); fixed point on look and κ in `tracking._track_update` (`tool.tracking.kappa_iter` = 4); κ rounded **up** on a grid of `tool.tracking.kappa_step_db` = 0.25 dB (conservative by at most this step) |
| 1 bis. Misses in the filter | steady-state Kalman **with misses** (rate 1 − `pd_update`): modified Riccati equation P = F (Pd·P_f + (1 − Pd)·P) Fᵀ + Q (`trackmodel.steady_pd`), used for the allowed errors and the pointing distribution |
| 1 ter. Correlated misses | the loss chain takes the Pd of each state **conditioned** on the previous misses: pointing errors of the successive looks drawn together (steady-state prediction, then coasting drift F x + w), navigation per look, target power shared if the period is below T₀ (`montecarlo.miss_chain_pds`); replaces the independent "coasting" Pd |
| 2. Eclipse (feedback on 3.2 and 5.2) | the eclipse is a **loss of the whole echo**, with probability ρ = share of the common S slots, in the cumulative detection criterion (Pd of each look × (1 − ρ), `detection.required_snr_db(echo_loss)`), whatever its level; coupling `_eclipse_rho` of the global fixed point (replaces `_eclipse_db`, mean loss); `scheduler.eclipse_flag_db` (V) now only serves for flagging (user's agreement); the Monte-Carlo rereads the plan with the same eclipse |
| 3. Initiation | the initiation looks measure at the accuracy they are sized for (the analytical model assumed them at least as accurate as the confirmation hand-over); covariance updates in Joseph form (negative variance on a poor measurement and a tight prior); in the Monte-Carlo, the established-track criterion never becomes stricter than the requirement (criterion A (b): accuracy held by the filter only when it is worse than the requirement) |

**Results** (same mission copy, full trial):

| | Initial trial | After the feedback |
|---|---|---|
| Search Pd FWD / KV / SHIPW, eclipse drawn | 0.912 / **0.886** / 0.892 | 0.929 / 0.901 / 0.903 (OK) |
| KV chain (requirement 10⁻³) | 1.84·10⁻³ (NOK) | 0 [0; 1.5·10⁻³] (OK) |
| KV/0 loss per update (drawn / analytical) | 1.39·10⁻² / 1.2·10⁻³ | 2.9·10⁻³ / 4.5·10⁻³ (OK) |
| KV/0 angle, range, velocity accuracies (requirements 0.87 mrad, 10 m, 5 m/s) | all above | 0.74 mrad, 6.2 m, 3.7 m/s |
| KV/1 loss per update | 8.9·10⁻² / 7.2·10⁻³ | **2.5·10⁻² / 8.6·10⁻²** (NOK) |
| KV/1 accuracies (requirements 2.18 mrad, 30 m, 10 m/s) | range 66 m | 1.82 mrad, 27.8 m, 8.1 m/s |
| Initiation KV/0, KV/1 (drawn / analytical) | 18 and 17 looks / 2.1 and 1.2 | 5.5 and 6.8 looks / 10.7 and 22 |
| Duration of the trial | 6.6 min | **20 min** |

The analytical model is now **conservative** on the loss, the looks and the duration of initiation (it was optimistic by a factor of 4 to 10); it is too conservative on KV/1 (loss × 3.5: the miss chain starts from the allowed pointing error, 0.42 lobe, whereas the filter holds 0.35 lobe thanks to κ rounded up). The KV/1 NOK is confirmed by the draw: with `pd_update` 0.90 and `n_miss_lost` 3 (V), a track at 250-500 km with a 2 s period is lost on 2.5 % of the updates; levers in the hands of the operator or the user (update Pd, period, `n_miss_lost`).

**Computation time**: the fixed point on κ resizes each update look (a second look space per track state, about 0.3 s each); rounding κ was not enough (20 min for the trial, against 6.6). Proposed approximation (same waveform, energy × κ, no new look space): **set aside for now** by the user.

**Robustness test** (request of the user: assess the robustness of the technical choices without overfitting the test missions; framing R1′, R2, R5′ and plan cache validated): `tools/robustness.py`, on demand, at most 20 min (`tool.robustness.budget_s`). The plan is sized on the class means; the **true targets** are drawn around them (`montecarlo.draw_truth`): RCS (class spread, ±2 σ, and aspect uniform over the sphere; RV head-on within 30°), velocity uniform over the extent of the sector, rotation (T₀) log-uniform from ÷3 to ×3, other Swerling case with a probability of 0.5, manoeuvre from 0 to the class acceleration. They are applied to search, to confirmation (Ku RCS) and to tracks. New evaluation mission, one sector per class, drawn once with its own seed and frozen (`tools/robustness_mission.json`); plan cached with the code fingerprint (`tools/.robustness_cache/`, local); reduced sizes (2 000 targets per sector, 500 tracks per bracket, 5 timelines per face) and cut down from the durations of the previous pass if the budget does not hold; report per class and sensitivities (share of unconfirmed targets, loss per update, per bin of each drawn parameter). Ranges of the drawn requirements: `[tool.robustness]` (proposed, the user can change them). First pass in progress: the plan of the six-sector mission takes more than 25 min on the laptop (budget exceeded as long as the plan is not cached).

**Flight tables and attitude** (question of the user): the plans are only valid for the mission preparation snapshot (waveform per θ cell only where there are positions; budgets per face, sky, eclipse, scheduler, tracking frozen; flight tables limited to frequency). Two points entered in `Roadmap.md`: fill all the θ cells (5.5 or 5.7), tables and replanning in flight (phase 6, referral of 5.2 P5).

**Rule for moving to phase 6 removed** (user, 28 October 2026): mission preparation no longer has to be finished before phase 6; steps 6.1 to 6.3 (scenario, propagation, geometry), independent of the RF model, move forward in parallel; 6.4 will go through a stable, versioned radar / simulator interface; 6.4 complete, 6.5 and 6.7 wait for the frozen RF model.

**Framing of steps 6.1 to 6.3** (validated by the user on 28 October 2026, all proposals): A1 package `sim/` (`scenario`, `propagate`, `geometry`, `engine`) separate from `radar/`; A2 section `[sim]` for the model, case-specific values in the scenario; A3 6.4 interface only defined (plan export, look → SNR and detection query, detection format), versioned; B1 JSON validated on loading; B2 UTC epoch, duration, fixed truth step 0.1 s, seed; B3 Earth by default, other bodies from `[sky.surface]`; B4 ship orbit as state vector or elements; B5 attitude: inertial, local orbital, waypoints joined at 30 °/s and 15 °/s² at most, pointing at a direction or an object; B6 objects from the library with overrides, initial state absolute or relative to the ship, appearance time; B7 groups (decoys, debris); B8 jammers as objects; B9 link to the mission, mission preparation navigation drawn from the scenario; C1 two-body + J2 without drag; C2 fixed-step RK4 with sub-steps; C3 impulsive Δv and finite thrusts; C4 Singer drawn (class); C5 proportional navigation N = 4 bounded by the class acceleration; C6 attitude of the objects per class; C7 analytical Sun and Moon; C8 up to 1 000 objects; D1 geometry seen from the ship (face and scan angle as in the optimiser); D2 aspect and RCS from the 5.1 tables, spread drawn per object; D3 occultation by the central body, structure mask; D4 sky in the `sky` format; D5 navigation at `repointing.nav_rate_hz` (100 Hz; 10 Hz in the framing, corrected), optional error, zero by default; D6 `.npz` journal and JSON summary; E1 physics tests; E2 three reference scenarios outside the test missions; E3 passes S1 to S4. **Requirement added**: scenario editor with a 3D preview (moving objects, orbits around the reference body or bodies) and playback of the scenario from the editor, without the RF part. **Block F validated** (28 October 2026): F1 "Scénario" tab of the application (PyQt5 + PyVista), first building block of the phase 6 GUI; F2 tree and forms validated on entry, JSON; F3 global view (reference bodies, orbits, Sun and Moon) and ship view (faces, relative moving objects, lines of sight, volumes of the linked mission); F4 static preview (trajectories over the duration, manoeuvres, appearances); F5 playback of a pre-computed propagation (play, pause, step by step, slider, ×1 to ×1 000, reverse); F6 trails, velocities, labels, events, animated attitude; F7 information on click (state, range, radial velocity, face, scan angle, aspect, S and Ku RCS); F8 real scale in the global view, adapted scale in the ship view; F9 without RF (6.4 will add looks and tracks to the same player); F10 passes S5 (editor), S6 (3D views and preview), S7 (playback and information), after S1 to S4.

**Still open**: KV/1 NOK (V values); analytical model too conservative on KV/1; validation of the chain at 10⁵; computation time of tracking; results of the robustness test; N3, refreeze, design notes; H11; K11 in S2.

### Session of 28 October 2026: exact state when resuming

Laptop. **Update late in the evening: everything is committed and pushed** (`bc30175`: 5.4, V6.34.0, refreeze, phase 6 S1, S2, S5; `6f4efce`: S3a). Points 1 to 3 describe the state in the morning, before coding; points 3 bis to 6 what was done afterwards; resuming is at point 5. This section completes the previous section ("Feedback on 3.2, 3.3 and 5.2 from 5.4").

**1. Already written in the files in the morning (since committed in `bc30175`)**

| File | Content |
|---|---|
| `radar/plan/montecarlo.py` | hand-over defect fixed (NaN SNR when a confirmation succeeds at an earlier attempt; `self.last_snr_ku = snr_h`); `accuracy_kappa`; `miss_chain_pds`; `draw_truth` / `_aspect_table`; truth (`truth`) in `draw_targets`, `sector_mc` (+ `f_ku`, record per target, confirmation with `ku_off_db`), `simulate_bracket` (`truth_cfg`), `tracks`, `run` (`stage_s`); eclipse reread with `_eclipse_rho` (`plan_eclipse_rho`); criterion A (b) never stricter than the requirement; RMS range / velocity error counted only after a successful update (`n_hit`) |
| `radar/track/trackmodel.py` | `steady_pd` (modified Riccati; returns the predicted covariance and the filtered one **after a successful update**, decision (a) of the user); `TrackState.with_kappa`, `nav_rad`; initiation at the accuracy of the looks; `_joseph` |
| `radar/track/tracking.py` | κ fixed point (`kappa_iter` 4, κ rounded up to the 0.25 dB step); `miss_chain_pds` for the loss chain; κ state passed on to the Monte-Carlo (`upd["state"]`) |
| `radar/rf/detection.py`, `radar/rf/radar_model.py` | `echo_loss` in `required_snr_db`; `rho = cum[4]` in `solve_look` |
| `radar/plan/optimizer.py` | `search_criterion` with `_eclipse_rho`; `_couplings` (ρ = share of the S slots); `_eclipse_db` removed |
| `infra/params.py` | `tool.robustness.` and `sim.` outside the fingerprint of the cost table |
| `radar_system.toml` | `tool.tracking.kappa_iter` = 4, `kappa_step_db` = 0.25; `[tool.robustness]` complete; `[sim]` `step_s` 0.1, `pn_n` 4; `[sim.bodies]` earth (μ 398 600.4418, J2 1.08262668·10⁻³, R 6 378.137 and 6 371 km) and moon (V) |
| `tools/robustness.py`, `tools/robustness_mission.json` | robustness tool; the frozen mission of the 1st version is **to be removed** (decision 3) |
| `sim/__init__.py`, `truth/scenario.py` | S1: format, validation, normalisation, loading |
| `ui/suite/scenario_tab.py`, `ui/suite/main_window.py` | S5: "Scenario" tab (tested off-screen and launched), added to the window |
| `tests/test_sim.py`, `tests/test_physics.py` | scenario tests; tests of the couplings, of the lost echo, of the filter with misses and κ |
| Documentation | this document (§1.5, §7.4, §7.11, §11 "Retours…", phase 6 rule removed, framing A to F of 6.1-6.3 and of the editor); `Roadmap.md` (5.4, open points, phase 6, two "flight tables / attitude" points); `radar_design(_fr).tex` at V6.33.0, **PDFs not compiled** |
| Local, outside the repository | `tools/.robustness_cache` (plan **out of date**: the code has changed since), `tools/.robustness_last.*` |

**2. Tests**: N1 228 tests, 1 expected failure (`test_cost_table_matches_the_parameter_file`: cost table out of date, to be regenerated by `tools/gen_cost_table.py`). N3 not launched.

**3. Decisions of the user to code (nothing is applied)**

| | Decision |
|---|---|
| 3.1 (decision 1a) | RV sized on the **body alone** (detection, confirmation, tracking). Optional class key `optics_in_detection` (default true; RV = false, V); `Target.optics_in_detection`; in `_factors`, optical factor zero if false; method `Target.physical()` = `replace(optics_in_detection=True, rcs_sizing_sigmas=0)`, used by `trackmodel.indices` (RCS level) and `montecarlo._aspect_table` (true targets) |
| 3.2 (decision 2) | sizing RCS at −k σ of the class spread (conservative value): `tool.targets.rcs_sizing_sigmas` = 2.0 (D); `Target.rcs_sizing_sigmas`; `sizing_margin()` applied to `body_rcs_m2` and `optics_rcs_m2` |
| 3.3 (decision 3) | new evaluation mission: one tracking bracket per tracked class; periods RV 0.5-0.9 s, GENERIC and SHIP 2-4 s; accuracies 20-50 m, 5-15 m/s, zone 0.3-0.5°; DEBRIS 100-400 km; SHIP keeps long ranges (1 000-4 000 km, use case); delete `tools/robustness_mission.json` |
| 3.4 (decision 4) | parallel Monte-Carlo (sectors, brackets, timelines; seed per element, identical results); κ approximation **accepted** (same waveform, energy × κ, no new look space; discrepancy to be measured); lighter mission |
| 3.5 (correction) | simulator navigation = `repointing.nav_rate_hz` 100 Hz (and not 10 Hz, D5 of the framing); rotation limits = `repointing.rate_max_dps` / `accel_max_dps2` |

**3 bis. Coding of the decisions (resumed on 28 October 2026, evening)**

| | Code |
|---|---|
| 3.1 | `[targets.RV]` `optics_in_detection` = false (V); `Target.optics_in_detection`, `Target.physical()`; optical factor zero in `_factors`; `physical()` in `trackmodel.indices` and `montecarlo._aspect_table` |
| 3.2 | `tool.targets.rcs_sizing_sigmas` = 2.0 (D); `Target.sizing_margin()` on the body and the optics. Sizing RCS in S: RV 1.27 → 0.034 m², GENERIC 1 → 0.1, SHIP 300 → 75, DEBRIS 0.01 → 0.001, DECOY 0.135 → 0.034, ST unchanged |
| 3.1-3.2, in addition (reported to the user) | saturation checks (Ku clipping alert, `attenuation_db`, `s_min_unsaturated_range_km`) on `physical()`: the brightest target, otherwise optimistic; a sector without `target_type` keeps its own RCS without margin (old behaviour); `target_summary` adds `rcs_mean_m2` and `rcs_sizing_sigmas` |
| 3.3 | `[tool.robustness]`: DEBRIS 100-400 km, periods RV 0.5-0.9 s, GENERIC and SHIP 2-4 s, zone 0.3-0.5°, 20-50 m, 5-15 m/s; one 0-R bracket per tracked class (`make_mission`); `tools/robustness_mission.json` and the cache deleted (regenerated at the first pass) |
| 3.4 | `montecarlo.run(workers)`: sectors, timelines (face, repetition) and tracking sectors in processes (`sector_task`, `sector_tracks`, `mission_scans`); seeds unchanged, results identical to the sequential computation; sequential within a worker process or under the parallel test bench. κ: `tool.tracking.kappa_mode` = "energy" (approximation, D) or "resize" (exact); the look keeps its waveform, energy and time × κ (`_look_scale`), SNR gain `snr_gain_db` reread by `montecarlo.track_look` and `_coast_pd` |
| 3.5 | nothing to code (navigation arrives in S4; `truth/scenario.py` already reads `repointing.*`); documentation corrected (D5) |

**4. Results of the day**

- Initial trial (copy of `mission_synthetic_mix`, KV `init_vt` 1 000): KV chain 1.84·10⁻³ NOK → defect fixed → 0.
- After the V6.33.0 feedback: search Pd FWD / KV / SHIPW 0.929 / 0.901 / 0.903 OK; KV/0 OK (loss 2.9·10⁻³); KV/1 NOK (2.5·10⁻², `pd_update` 0.9 and `n_miss_lost` 3 in V); analytical model now conservative; trial 20 min (against 6.6).
- **Robustness test no. 1** (122 min: plan 93, tracks 29): ST and SHIP OK; GENERIC Pd 0.863 / confirmation 0.983 NOK (spread 5 dB); RV Pd 0.748 / confirmation 0.105 NOK (optics lost beyond 5° from the nose: S 1.27 → 0.17 m², Ku 13.8 → 0.17 m²); DECOY confirmation 0.985 NOK; DEBRIS out of range (plan 457-509 km for 710); tracks not played (drawn brackets not tenable). Hence decisions 1a, 2, 3 and 4.

- **After the coding (V6.34.0)**: N1 228 tests passed, 1 expected failure (cost table, regenerated since: the test passes); sequential and parallel Monte-Carlo **identical** (`mission_synthetic_mix`, reduced sizes; no gain on this mission, a single tracking sector takes 46 s out of 54 there); V6.33.0 and V6.34.0 log at the head of `radar/rf/radar_model.py`; `.tex` at V6.34.0, PDFs compiled (39 pages).
- **Robustness test no. 2** (331 s, against 122 min; plan 283 s, search and confirmation 14 s, timelines 5 s, tracks 28 s; on battery): ST, RV, SHIP, DECOY OK in search and in confirmation (true Pd 0.977 to 1.000, confirmation 1.000); **GENERIC and DEBRIS without a position within range**: at the sizing RCS (−10 dB, spread of 5 dB), GENERIC reaches 1 461-1 939 km for 2 920 requested, DEBRIS 56-75 km for 180; GENERIC, RV, SHIP tracks OK (loss 3.3·10⁻³, 2.0·10⁻³, 1.7·10⁻³; analytical model 20 to 30 times more conservative); RV in ALERT (analytical initiation 1 look against 1.4 drawn); RV and SHIP chain OK. **Decision of the user**: result accepted as it is (the test missions are not representative); `rcs_sizing_sigmas` stays at 2 and the class spreads unchanged.
- **Validation of the chain at 10⁵** (V6.34.0; copy of `mission_synthetic_mix`, KV at `init_vt_sigma_mps` = 1 000; 10⁵ targets per sector, 34 000 tracks per bracket; plan 614 s, draws **206 s**, against 3 to 5 h expected): KV chain **5.5·10⁻⁵ [2.4·10⁻⁵; 2.0·10⁻⁴]** (requirement 10⁻³, OK; analytical 5.0·10⁻⁴, conservative) over 90 302 confirmations (P 0.99994) and 57 372 initiations without loss (bracket 1); search Pd FWD / KV / SHIPW 0.925 / 0.903 / 0.900 OK; confirmation 1.000 on all three sectors (K10: S2 discrepancy of SHIPW gone); KV/1 OK (loss 2.6·10⁻³, analytical 4.7·10⁻²); **KV/0 in ALERT**: drawn loss 6.1·10⁻⁴ [6.0; 6.3]·10⁻⁴ against 3.0·10⁻⁴ analytical (optimistic by a factor of 2, under `p_loss_max` 10⁻²; to follow up in M4); accuracies below the requirements.

- **Validation at 10⁵, N3, refreeze**: see above; N3 (119.9 min, on battery with one sleep): 267 tests passed, the 10 frozen-output tests and 3 tests left at V6.31 (K3 confirmation attempts, Kalman with misses, objects of E_RV_SPJ which no longer confirms) failing before the refreeze; the 3 tests updated (the code was right); refreeze and `JOURNAL.md`.

**6. Phase 6 (same evening)**

- **S2 propagation**: framing P1 to P12 validated by the user ("ok"); P2 poles in `[sim.bodies]` (Earth: ICRF Z axis, precession neglected; Moon: IAU pole, constant terms); P4 `sim.log_step_s` = 1 s (D); P8: the truth takes the Singer intensity of `trackmodel` without the filter floor. `truth/propagate.py` and 6 tests (`tests/test_sim.py`, 21 tests passed; thrust tolerance at 5·10⁻⁴ m/s: gravity gradient over the drift of the object).
- **S3 geometry, framing** (proposal G1 to G9; answers of the user):
  - G1: `t_s` of a waypoint = **start** of the rotation; trapezoidal profile (acceleration `repointing.accel_max_dps2`, cruise at the user's `rate_dps`, at most `rate_max_dps`); the attitude reached is then **held** (followed if it moves) until the next waypoint; a moving attitude is aimed at the planned end-of-rotation time, then followed; following beyond the limits turns at the maximum and is logged.
  - G2: a waypoint accepts an attitude **fixed in a frame** (inertial or local orbital), a **notable attitude** (prograde, retrograde, normal +, normal −, radial in, radial out) or an orientation **relative to a target object**; the `inertial`, `lvlh`, `point` modes of the format become waypoints. **Axes** (user): Z roll axis (the axis that points), the XZ plane represents "the horizontal" (roll 0 = wings level); the attitude is **measured relative to the orbital plane**.
  - G2 bis: the ship (OWNSHIP), the **SHIP** and the **RV** can all fly an attitude by waypoints in the same format.
  - G5: default attitudes of the objects accepted (RV and DECOY nose on their velocity relative to the ship, GENERIC and SHIP on their inertial velocity, DEBRIS tumbling at `rotation_dps` about a drawn axis, ST towards the ship).
  - Conventions validated ("validé, go"): orbital reference (yaw = pitch = roll = 0) Z along the track T, Y = normal N = r × v, X = −R (towards the central body); angles in aircraft order: yaw about Y (positive: nose towards +X), pitch about the new X (positive: nose towards +Y), roll about the new Z (positive: +X wing down); "inertial": same angles from the ICRF axes; direction attitude: Z on the direction, X in the orbital plane (X = N × Z; along the velocity for normal ±), then `roll_deg`. The ship frame of step 3.0 is kept: the four faces are spread around the nose axis Z (user).
  - Two deviations validated: (1) a rotation not finished at the next waypoint is **logged** at run time, not refused at loading (the angle depends on the orbit and the targets); only `rate_dps` > `rate_max_dps` is refused; (2) SHIP and RV fly with the limits of the ship (`repointing.rate_max_dps`, `accel_max_dps2`) as long as no class key exists.
  - **S3a coded (attitude), commit `6f4efce`**: `truth/attitude.py` (format, conventions, target attitudes, follower limited in acceleration and rate with anticipation of the rate of the target attitude; discrete law that stops exactly on the attitude, w² = 2a(φ − w·dt/2): rotation of 60° at 10 °/s in 6.7 s for 6.67 s ideal); `ship.attitude` = list of waypoints (default prograde, roll 0), `attitude` key of the SHIP and RV objects (target "ship" possible); `propagate` advances the followers at each step, records the quaternions at each step (`Truth.attitude`, SLERP), `att_events` log; a relative state in the ship frame takes the current attitude; editor: list of waypoints in JSON (waypoint editor to come); 5 tests (28 tests of `test_sim.py`, N1 256 tests passed).
  - Remaining: **S3b** (G3 face and scan angle, G4 interpolation, G5 default attitudes of the objects, G6 aspect and RCS, G7 occultation and structure mask, G8 Sun and Moon, tests).

**7. Session of 29 October 2026: S3b geometry (framing G3 to G9 validated by the user, "validé, go")**

| | Decision | Code |
|---|---|---|
| G3 face and scan angle | a single rule for the whole tool: owning face (meridian planes at ±45°, cone of the scan limit, largest w), θ and (u, v) in the face; −1 outside every face | `radar/plan/optimizer.face_of` (taken out of `Sphere`, identical results); direction of the object in the ship frame through the flown attitude |
| G4 instants | geometry at any instant: cubic Hermite position + velocity between the points of the journal (`sim.log_step_s`), attitude by SLERP; an object that appears or disappears within the interval is extrapolated linearly from the point it has; error threshold 1 m (test) | `sim/geometry.states_at` |
| G5 default attitudes | RV and DECOY nose on their velocity relative to the ship, GENERIC and SHIP on their inertial velocity, DEBRIS tumbling at the class `rotation_dps` about an axis drawn once per object (nose normal to the axis), ST towards the ship, any other class towards the ship; an object that flies waypoints (SHIP, RV) keeps its attitude | `geometry.NOSE_RULES` |
| G6 aspect and RCS | aspect = angle between the nose and the direction of the ship; RCS = aspect table of the class as it is (`Target.physical()`, without the −2 σ margin) at the centres of the S and Ku usable bands, + an offset per object drawn once (`rcs_spread_db`, truncated at `sim.rcs_trunc_sigmas` = 2, D, as in the robustness test) or imposed by the scenario key `rcs_offset_db` (objects and groups); Swerling fluctuation not drawn (6.4) | `Target.aspect_table_db` (taken out of `montecarlo._aspect_table`, identical results) |
| G7 occultation and structure | line of sight cut by the Earth or the Moon (spheres at the mean radius); structure mask: blocked fraction of the aperture tube of the owning face (`environment.blockage`, geometric, the same in S and in Ku), loss per pass, masking flag above `ship.block_mask_db` | `Geometry.occulted_by`, `block_f`, `block_loss_db`, `masked` |
| G8 Sun and Moon | Meeus, chapters 25 (Sun, ~0.01°) and 47 truncated (Moon: 60 terms in longitude and distance, 30 in latitude, ~10″); ecliptic and equinox of date → mean equator of date → J2000 / ICRF axes by the IAU 1976 precession (frame bias ~20 mas neglected); TT = UTC + `sim.tai_utc_s` (37 s, D, constant) + 32.184 s; Sun radius `sim.sun_radius_km` = 695 700 km (D, IAU 2015); outputs: direction in the ship frame, distance, apparent radius, face and θ of the Sun, the Earth and the Moon, angle of each object to each of them, share of the solar disc hidden by the Earth or the Moon (flat discs: umbra 1, penumbra in between) | `truth/ephemeris.py`, `Geometry.body_*`, `ship_shadow` |
| G9 tests | `face_of` rule; Hermite under 1 m (ship in orbit, RV in proportional navigation); aspect, RCS, direction and structure; occultation and shadow; ephemerides against examples 25.a and 47.a of Meeus | `tests/test_sim.py` (5 tests) |

No change of `MODEL_VERSION`: `face_of` and `aspect_table_db` are code moves with no effect on the results of the RF model. Tests (user's agreement): `tests/test_sim.py` **33 tests passed** (correction made along the way: `face_of` accepts a direction alone).

**8. Session of 29 October 2026: S4 navigation, sky, mission link, journal (framing N1 to N14 validated by the user, "validé, go")**

| | Decision | Code |
|---|---|---|
| N1 navigation | messages at `repointing.nav_rate_hz` (100 Hz) in the `nav` format of `radar/rf/frames.py` + `w_ship_dps` (angular rate, ship frame), computed on demand from the truth (Hermite, SLERP); same seed, same stream | `sim/engine.Navigation` (`message`, `state`, `series`, `times`) |
| N2 errors | zero by default; `meta.nav_errors` = true: white noise per message on the attitude (`repointing.attitude_sigma_arcsec`, per axis) and the angular rate (`repointing.rate_sigma_dps`), message dated t describing t − `repointing.nav_latency_s` | same |
| N3 position and velocity | `sim.nav_pos_sigma_m` = 1 m and `sim.nav_vel_sigma_mps` = 1 mm/s (D, optimistic end 2050-2060), constant offsets drawn once per run | `Navigation.dr_km`, `dv_kms` |
| N4-N5 sky bodies | Sun (`meta.sun_type`, default `sun`), Earth (`meta.earth_type`, default `earth`, worst case), Moon (`moon`), direction and apparent radius from the S3b geometry; a body entirely hidden behind a nearer one is removed | `engine.sky_at` |
| N6 galactic frame | north galactic pole (α 192.85948°, δ 27.12825°) and centre (α 266.40510°, δ −28.93617°) in ICRF, `sim.galactic` (D), rotated into the ship frame | same |
| N7 clutter Doppler | `closing_mps` = velocity of the ship towards the centre of the body; `closing_spread_mps` = horizontal velocity × sin(apparent radius) (centre to the edge of the disc); velocity of the Moon by centred difference of the ephemeris | same |
| N8 jammers | object carrying an SOJ jammer → `jammers` entry of the sky (direction, distance), unless it is occulted; SPJ left on their object (6.4) | same |
| N9 mission at t | copy of the scenario's mission with `global.nav` (one message) and `global.sky` (ship frame), checked by `frames.validate`, `sky.validate` and `sky_nav_alerts`; a `nav` or a `sky` already present is replaced with an alert; "Export mission at t..." button of the Scenario tab (the scenario is propagated up to t) | `engine.mission_at`, `gui/scenario_tab.export_mission` |
| N10-N11 journal | compressed `<nom>.npz`, atomic write: scenario (JSON), journal version, `MODEL_VERSION`, fingerprint of the **whole** parameter file, truth in float64, attitudes, events, geometry in float32; navigation at 100 Hz only with `meta.log_nav`; reread with `engine.load_journal` | `engine.save_journal`, `load_journal` |
| N12-N13 summary | `<nom>.summary.json` next to the scenario, overwritten at each run: name, epoch, duration, bodies, versions, computation time, objects per class, impacts, shadow and total shadow periods of the ship, attitude events; per object: appearance, impact, start of proportional navigation, pass distance, minimum distance and its time, time per face, outside any face, occulted, masked, RCS offset | `engine.summary`; launcher `python -m sim.run scenario.json` (`sim/run.py`) |
| N14 tests | navigation without error = truth; errors: standard deviations, delay, constant offsets, reproducible stream; valid sky (Earth: apparent radius, Doppler of a circular orbit; jammer at its distance) and mission at t without sky / navigation alert; journal reread identically and consistent summary | `tests/test_sim.py` (4 tests) |

New scenario keys (`meta`): `nav_errors`, `log_nav` (booleans, default false), `sun_type`, `earth_type` (types from `[sky.tb_k]`), editable in the tab. No change of `MODEL_VERSION` (simulator only).
Tests (user's agreement): `tests/test_sim.py` **37 tests passed** (one test tolerance corrected: the summary gives the distances to the metre).

**9. Session of 29 October 2026: waypoint form (W), 3D views (S6) and playback (S7) (framing W1 to W3, V1 to V5, L1 to L6 validated by the user, "validé, go")**

| | Decision | Code |
|---|---|---|
| W1-W3 waypoints | list sorted by t (the first without rotation rate, the others with one), + / −, waypoint form: t, rate, attitude type (fixed: frame, yaw, pitch, roll; direction: roll; target: scenario object or "ship", roll); validation by `attitude.validate`; raw JSON field removed; a SHIP or RV object flies waypoints on request (check box; by default towards the ship), otherwise the attitude of its class | `gui/scenario_tab.WaypointList`, `_waypoints_box` |
| V1-V2 view and computation | one display, global view / ship view selector; "Propagate" as a background task (progress bar, a more recent request cancels the previous one); "auto" relaunches 1 s after each valid modification below `tool.display.sim_auto_max_cells` = 2·10⁶ rows × steps (D) | `gui/sim_view.SimView`, `SimWorker` |
| V3 global view | real scale in km: central body (Earth as a plain sphere, Moon textured), trajectories per class (ship in black), direction of the Sun, other body at its true place as an option, markers (appearances, manoeuvres, proportional navigation, impacts), ship as an enlarged trihedron (attitude) | `_build_global`, `_frame_global` |
| V4 ship view | mock-up, faces; objects at their exact direction, distance on a logarithmic scale of `tool.display.sim_ship_view_r` = [1.2; 3] (D, nearest and farthest object of the run), distance rings per decade; lines of sight in the colour of the face, grey if occulted or outside any face, orange if masked | `_build_ship`, `_frame_ship` |
| V5 volumes of the linked mission | mission at t (S4) resolved in the ship frame, redrawn when stopped and every 1 s of simulated time during playback | `_draw_volumes` |
| L1-L3 playback | play / pause, step ± (journal step), slider, ×1 to ×1 000, reverse direction; t and UTC; `tool.display.sim_fps` = 20 (D), positions interpolated (Hermite) at each frame, information at the nearest recorded point; trails of `tool.display.sim_trail_s` = 60 s (D), labels, velocity vectors (global view) and nose (ship view: new output `Geometry.nose_ship`) | `toggle_play`, `_tick`, `step` |
| L4-L5 events and information | list of the events (appearances, manoeuvres, proportional navigation, impacts, attitude events, shadow), a click leads to it; information on the object clicked or chosen: state, range, radial velocity, face, scan angle, aspect, S and Ku RCS, occultation, masking | `_fill_events`, `_on_click`, `_show_info` |
| L6 journals | "Run" (saved scenario: journal and summary, `sim.run`, as a background task), "Open run..." (rereading a `.npz` without recomputation) | `run_journal`, `open_journal` |

`ScenarioTab(grid, view)`: the grid of the main window is shared; `view=False` for the tests of the editor alone. Tests: `test_waypoint_editor`, `test_sim_view_offscreen` (`tests/test_sim.py`); **39 tests passed** (user's agreement). Real launch of the application (demonstration scenario: RV in proportional navigation, jammer SHIP, DEBRIS, 5 decoys): propagation, global view, ship view with the mission volumes, information and playback work; corrected after the launch: labels always visible (hidden by the mock-up), "−0.00 dB" displayed as 0.00.

**Requests from the user (29 October 2026, after commit `0f9533e`)**:

| Request | Code |
|---|---|
| The Moon around the Earth in every scenario | global view: Earth and Moon always drawn at their true place at instant t (ephemeris S3b), the Moon's orbit over one sidereal month centred on the run; the « other body » box is removed. display at first, then attraction added to the propagation (« All celestial bodies » row below) |
| Zoom during playback | playback reschedules itself after each frame, leaving at least `MIN_IDLE_MS` = 15 ms to the event loop (wheel and rotation active during playback); « Zoom + / − » buttons (camera moved closer, factor 1.5); « follow the ship » box: the camera follows the ship, framed on the objects around it (at least 50 km); ship trihedron of constant size on screen; points of all objects in a single actor (cheaper frames) |
| Texture of the Earth | `assets/textures/earth.jpg` (8192 × 4096, equirectangular), on a sphere with texture coordinates (u = (longitude + 180) / 360, v = (latitude + 90) / 180); the Earth rotates by its sidereal time (GMST IAU 1982, UT1 taken equal to UTC, pole on Z ICRF like the propagation); the Moon keeps its visible face towards the Earth (IAU pole, librations neglected) |
| The Sun in the view | textured sphere `assets/textures/sun.jpg`, **at its true place, 1 AU** (request from the user, 29 October 2026; first drawn at 3 lunar distances): near clipping plane at 10⁻⁹ of the far plane and celestial bodies drawn by their front faces only, to keep nearby objects sharp with the Sun far away; « centre on » also offers Earth, Moon and Sun (framing at 4 radii); it lights the scene with parallel rays (day and night sides of the Earth and the Moon, weak fill lighting for the night); the Sun arrow stays near the central body. its attraction is in the propagation (« All celestial bodies » row) |
| Centre the view on any object, OWNSHIP included | « centre on » list (central body, OWNSHIP, each object); a **click** on a body shows its information, a **double-click** centres the view on it and follows it (global view and ship view); information specific to the ship (state, altitude, nose, angular velocity, shadow); near clipping plane reduced (ratio 10⁻⁹ from the Sun at 1 AU) to keep nearby objects with the Moon and the Sun far away |
| Dark background | `#0b1020` in both views, light texts and frames |
| All celestial bodies orbit around their reference body and act on the model (O1 to O5, validated « validé, go ») | the positions of the celestial bodies already come from the ephemerides at every instant (the Moon turns around the Earth in every scenario: 0.02° in 120 s, 13° per day). **Addition to the propagation (S2, revises C1)**: attraction of the other celestial bodies on the ship and the objects, Sun and Moon around the Earth, Sun and Earth around the Moon, differential term μ_b [(r_b − r)/\|r_b − r\|³ − r_b/\|r_b\|³] of the frame centred on the central body; positions of the celestial bodies on a 60 s grid, cubic between the points (deviation from the ephemeris < 1 m); `sim.third_body` = true (D, can be switched off for comparison), `sim.sun_mu_km3_s2` = 1.32712440018·10¹¹ (D, IAU); order of magnitude in low orbit ~10⁻⁶ m/s², drift of a few km per day in geostationary orbit. Playback up to ×100 000 (to watch the Moon travel its orbit) |

**10. Session of 29 October 2026: step 5.4, pass M4 (framing Q1 to Q8 validated by the user, « y »; model V6.35.0)**

| | Decision | Code |
|---|---|---|
| Q1 verdict rows | each sampled quantity becomes a constraint of the verdict, source « MC »: cumulative Pd and confirmation P per search sector, 95 % confirmation latency per sector, late updates per face and band, loss per update per tracking bracket (initiation included in its state), chain; columns quantity, analytical, Monte-Carlo, interval, requirement, state; the state of the mission is recomputed with them (a NOK according to Monte-Carlo makes the mission NOK, A3); the model's rows take the source « model » | `validation.montecarlo_rows`, `merge_montecarlo`; `summary_lines` |
| Q2 vocabulary | Monte-Carlo states OK / ALERT / NOK (« ALERTE » before), those of the verdict | `radar/plan/montecarlo.py` |
| Q3 `load_ceiling` | sampled timelines replayed with all loads × g (search looks, updates, confirmations, false alarms, same mix and same durations); largest g by bisection (`tool.montecarlo.ceiling_bisections` = 6, D) between 1 and a full occupancy of the most loaded face, such that on all faces and bands the 95 % latency (upper bound of its interval) stays under each sector's requirement and the late updates under Q4; proposal = g × transmit-time occupancy of the most loaded face and band, at most 1; detail per face; the cause of the limit is given | `montecarlo.holds`, `transmit_loads`, `propose_ceiling`; `face_timeline(…, g)`, `_arrivals(…, g)` |
| Q4 late updates | `tool.montecarlo.late_update_max` = 1 % (D): a late update is a miss (4.3); with an update Pd of 0.9, at most 10 % more misses | `[tool.montecarlo]` |
| Q5 scope | transmit time only (energy, heat, computation keep the mission's ceiling); **proposed, never applied**: the user carries it over into the mission or into `radar_system.toml` | `mc["load_ceiling"]`, `verdict["montecarlo"]` |
| Q6 interface | « Monte-Carlo » button of the Results tab (background task, plan recomputed with its kept plans, progress, cancellation), « Monte-Carlo report » button (text report), source / analytical / interval columns of the verdict table, the proposal in the verdict summary | `gui/results_tab.MonteCarloWorker` |
| Q7 KV/0 | ALERT kept as it is (sampled loss ×2 the analytical one, far under `p_loss_max`); back to 3.3 only if the gap exceeds a factor of 3 or approaches `p_loss_max` | — |
| Q8 version and tests | model V6.35.0; `tool.montecarlo.` outside the fingerprint of the cost table (the table does not depend on the Monte-Carlo settings); tests `test_mc_rows_enter_the_verdict`, `test_mc_load_ceiling_bisection` (`tests/test_physics.py`); N3 and refreeze in M5 | |

Runs (with the user's agreement): targeted tests (`-k "mc_ or validation or verdict"`) **13 passed**; cost table regenerated (2 min 12; only the fingerprint and the timestamp change, identical values); **Monte-Carlo of `mission_veille500`** (test mission, not a performance; 112 s: plan 84 s, search and confirmation 11 s, timelines 4 s, ceiling **12.5 s**): state OK, sampled Pd 0.901 to 0.920, confirmations 0.999 to 1.000, latencies 7 ms and 0.107 s; **proposed ceiling 100 %** of the transmit time (load ×19.1: F1 S from 5.2 % to 100 %), limited by nothing: this mission has no tracking (no update) and its latency requirements (2 s, 160 s) are far away. **Limit to note**: the timeline has a finite window (10 revisits); near full occupancy, an unstable queue has no time to diverge, and a 100 % proposal on a mission without tracking only says that time is not the constraint. **Monte-Carlo of `mission_synthetic_mix`** (test mission; 542 s: plan 471 s, search and confirmation 8 s, timelines 5 s, tracks 48 s, ceiling 8.8 s): state ALERT (only KV/0: sampled loss 5.8·10⁻⁴ against 3.0·10⁻⁴ analytical, ×1.9, under `p_loss_max` 10⁻², kept in ALERT, Q7); Pd 0.901 to 0.929, confirmations 0.999 to 1.000, latencies 7 to 80 ms, no late update out of 39 000, KV chain 0 [0; 2.3·10⁻³]; **proposed ceiling 100 %** (load ×37.9: F1 S from 2.6 % to 100 %, **Ku only at 1.5 %**). **Finding**: a factor g common to both bands fills the S band (search) well before the Ku band, where the confirmations and the updates are: the latencies and the delays, which are Ku tasks, are never put to the test; question put to the user (one factor per band).

**Correction validated by the user (29 October 2026): one factor per band.** The load of **a single band** is multiplied by g_b, the other stays at its specification. S: more search looks, hence more false alarms and more detections sent to confirmation; Ku: more updates, initiations, break-ins and confirmations. Confirmation arrivals go as g_S × g_Ku. Per band, bisection on g_b between 1 and a full occupancy of its most loaded face, same criteria (latency upper bound, late updates); ceiling of the band = g_b × load of its most loaded face, at most 1; **proposal = the lower of the two bands**, both are displayed (`mc["load_ceiling"]["bands"]`). `face_timeline(…, g={"S": …, "Ku": …})`. Test `test_mc_load_ceiling_bisection` rewritten (one band loaded at a time, the lowest band retained).

**Performance of the 3D view** (request from the user, 29 October 2026, measured before and after, 60 frames per case, real window): rendering already takes place on the **NVIDIA RTX 4080** under `python.exe` as under `pythonw.exe` (GPU preference of `main.py`, screen on the 4080); the time was being lost on the Python side. Corrections: dynamic actors created once and points updated in place (`SimView._poly`, a single polyline for all the trails, colours per point or per segment), labels through a `vtkLabeledDataMapper` updated in place (`_Labels`), a single render per frame (the Qt refresh), mission volumes built once from the navigation at t and then **rotated** with their frame (rebuilt beyond `VOL_REBUILD_DEG` = 5° of rotation), aspect tables of the classes cached (`sim/geometry._aspect_tables`). Time per frame (median): lunar global view 22.4 → **5.6 ms**, ship view 22.0 → **9.1 ms**; terrestrial with volumes ×1 10.3 → **4.9 ms**, ×100 95.2 → **9.2 ms** (at worst 33.6 ms, one volume rebuild); no actor accumulates. Display checked again on screen.

**Ship view, two requests from the user (29 October 2026)**: (1) a **« 1:1 scale »** box that switches between the logarithmic scale of distances and the true distances in km (in 1:1, the model and the face layer, of unit size, are not drawn: the ship is shown by its X, Y, Z axes of constant size on screen; the mission volumes are at their true size, `build_sector_volume_km`, rotated with their frame as in log scale); (2) **range rings of roughly constant size on screen** (at `RING_FRACS` = 0.25, 0.5 and 0.75 of the visible half-height around the ship), each carrying the round 1-2-5 value closest to the distance its radius represents at the current zoom (extended log law, or km in 1:1); updated at every frame and at every camera movement (wheel included). Correction requested by the user (screenshot): in log scale too, the rings **always** keep the same place on screen, whatever the zoom; only the displayed value changes, through the view's log law extended beyond the nearest object and the farthest one (ring radius unbounded, `_ring_radius`). Checked on screen in both scales and when zooming out. Then (screenshot from the user on a view 5 120 px wide): the rings cover **the whole 3D view**, up to its corners (partly drawn), spaced by `RING_STEP_FRAC` = 0.25 of the visible half-height, taking into account the width of the view and the tilt of the ring plane (at most 60); in 1:1 by round steps in km (22 rings from 100 to 2 200 km in the trial), in log by the extended law (beyond the farthest object, astronomical distances, up to 10³⁰⁰ km to stay within floating-point numbers: an extreme zoom-out made the computation overflow, `OverflowError`, fixed). **Zoom-out bounded** (user) at `tool.display.sim_max_view_km` = 2·10¹³ km (≈ 130 000 AU, D): at every camera movement, its distance is brought back to the one at which the horizontal edge of the view represents this distance (global view and ship view 1:1: in km, camera at most at 1.57·10¹³ km on the trial's screen; ship view in log: by the extended law); no ring beyond. Checked on screen in all three cases. **Revised (user, 29 October 2026)**: on a very wide screen (3D view of 4 340 × 760 px), the bound taken on the horizontal edge left in log a half-height of 1.4 units at maximum zoom-out, less than the radius of the farthest object (3): the bound now applies to the **half-height** (the smaller dimension), 2·10¹³ km reachable in all directions. Two defects found by the user along the way: (1) a single object, or objects all at the same distance, gave a log scale without extent, hence a tiny zoom-out bound and a camera stuck to the model: the scale now covers at least one decade (`LOG_MIN_SPAN`); (2) an object added by « + object » started at 1 000 km at φ = ε = 0, that is +X of the ship frame, towards the centre of the Earth in prograde attitude, hence under the surface (impact at 0.1 s): it now starts 1 000 km ahead of the nose (ε = 90°). **Equidistant rings in log scale** (user, screenshot): the 1-2-5 rounding of each ring spaced them irregularly (0.30, 0.40, then 0.30 decade); in log, the rings are now at a **constant step in decades**, a round step (`DECADE_STEPS`: 0.1, 0.2, 0.25, 0.5, 1, 2, 5… decades) chosen closest to a quarter of the visible half-height, values 10^(k × step) written with 3 digits (trial: one ring per decade, from 1 m to 10¹³ km); tested equidistant at five zoom levels. In 1:1, the round steps in km already were. **Celestial bodies in the ship view** (user): « celestial objects » box (unchecked by default): Earth, Moon and Sun textured and oriented as in the global view (frame of the celestial body → ship frame), in their true direction seen from the ship; in 1:1 at their true distance and size (lunar trial: the Moon 100 km below OWNSHIP); in log, the **surface** at the scale distance of their altitude, their true apparent size kept (centre D = d_surface / (1 − R / distance), radius D R / distance), to stay clear of the model. The default camera of the ship view is placed on the side opposite the central body (otherwise it fell inside the Moon and the sphere, drawn by its outer faces, disappeared). Tested (Moon at its true distance in 1:1, celestial bodies hidden when the box is unchecked) and checked on screen. **Depth test** (user: the rings and lines could be seen through the hull): regression from the near-plane tolerance at 10⁻⁹ (Sun at 1 AU): with the camera surrounded by the scene (the rings), VTK placed the near plane at 10⁻⁹ × the far plane and the depth buffer lost all precision; before each render, the near plane is now at least at `NEAR_FRAC` = 1 % of the distance from the camera to its focal point, the far plane remaining VTK's (checked on screen: close ship view, planes 0.027 to 14.4, the hull hides the rings; global view on the Sun at 1 AU and on OWNSHIP, near plane 19.8 km). **PPI rings** (user, name proposed « PPI rings » rather than « fixed frame », which would suggest a frozen scene): box of the ship view; when checked, the rings are drawn in the screen plane passing through the ship, as true circles, and stay there while the view rotates (the ship, the celestial bodies and the objects rotate); same values carried (log or 1:1) and same coverage of the view; tested (rings in the screen plane after two rotations) and checked on screen. **Size of the model in the ship view** (user): the ship view builds the model and its labels itself (`SimView._build_ship`) and rescales it at every camera movement (`_scale_model`): in log, **constant size on screen** (its axes at `tool.display.sim_model_screen` = 0.6 of the visible half-height, D), with the face layer, the normals, the axes and the mission volumes (the model's equator, a ring without distance that rotated with the ship, is removed at the user's request) that rest on the face layer; in 1:1, **true size** (about 0.15 km; face layer, normals, axes and equator not drawn, the ship's axes being the dynamic ones). Checked on screen (log: same size zoomed in and zoomed out; 1:1: 150 m model between 20 m rings). **Zoom-in bounded** (user): in all views, the innermost ring (a quarter of the visible half-height) does not go below `tool.display.sim_min_ring_km` = 0.5 km: global view and 1:1 in km (half-height ≥ 2 km; 1:1 trial: camera at closest at 7.5 km, the 150 m model is small there), log by its law; no ring under 0.5 km is drawn. In log, when the scale is very compressed (objects from 0.0025 to 300 km in the trial), the two bounds contradict each other (zoom-in to more than 30 units, zoom-out to less than 25.5): the zoom-out prevails, the 0.5 km minimum being held by the rings not drawn. **Centre of rotation of the ship view** (user: the rings shifted when rotating the view): the default camera, taken over from the Mission preparation, aimed 0.12 above the centre of the ship, whereas the rings start from it; it now aims at the centre of the ship, which is also the pivot of the rotations: without displacement (pan), rotating the view no longer moves the rings. **« Recentre »** button: return to the centre of the view (the body chosen in « centre on », otherwise the ship or the central body), zoom and orientation kept. Tested (focal point at the centre after the rotations, rings centred on it, « Recentre » cancels a displacement). **Window size at launch** (user): `tool.display.window_size` = 2 560 × 1 440 (`MainWindow.show_default`, called by `main.py`), centred on the screen's available area (taskbar excluded) and never larger: a dimension that does not fit is brought back to this area (2 560 × 1 344 on the user's screen, 5 120 × 1 440 with its taskbar); when neither fits (1 920 × 1 080), the window is maximised on this area. The test revealed a **minimum width of 3 925 px** (already present: toolbars on a single line and Mission preparation panel without horizontal scrolling): toolbars of the 3D views in `FlowLayout` (`ui/suite/widgets.py`, wrapping to the next line when space runs short), Mission preparation panel always as wide as its contents when the screen allows, otherwise with horizontal scrolling, leaving 700 px to the view; minimum width brought down to 1 361 px. Tested (three simulated screens: 3 840, 5 120 and 1 920 px) and checked by launching the real window. **Scenario tab reorganised (R1 to R6, user, 29 October 2026)**: « compact » layout (`tool.display.scenario_layout`, the old one kept under « classic » for a rollback): a single column on the left, tabs « Scenario » (the tree above the form of the chosen element, which scrolls) and « Events » (the list of events); the information card in a box of the 3D view, top left corner, shown only when a body is chosen (« info » list of the options bar, click or double-click); the validation in one line (« ✔ Scenario valid » or « ✖ n problem(s) », list on hover and on click); the file buttons, the validation and the file name in the first bar of the view; the playback bar at the bottom. Measured on the 2 560 × 1 344 window: 3D view of 2 201 × 1 223 px. Tested (both layouts, validation, information box). **Range zoom in log scale** (user: the zoom bounds constrained to a single level; number of rings not compliant): in log, the camera keeps its distance and the zoom (wheel, buttons) changes the **scale itself**, like a PPI: a radius r carries 10^e(r), e(r) = log₁₀(0.5 km) + (r / H − 1/4) S / (3/4), H the visible half-height; 0.5 km (`sim_min_ring_km`) at a quarter of H, S decades from a quarter of H to H, S between 0.6 (2 km at H) and the value that puts the farthest ring of the view (its corners) at 2·10¹³ km (`sim_max_view_km`); at the start, the farthest object of the run at 0.8 H. The objects follow the scale (below 0.5 km towards the centre), the rings fill the view, equidistant (round step in decades); no bound can contradict another any more. 1:1 and global view unchanged (camera bounds). Along the way: the shape of the view (ring coverage, bounds) taken from the render window and not from the Qt widget, which can differ. Checked on screen (lunar: default 3.8 decades, 13 rings from 1 to 10¹² km; zoom-in 1.25 decade, from 1 to 10⁴ km; maximum zoom-out, rings up to 10¹³ km); tested. **Azimuth rays** (user): in ship view outside PPI, 8 rays in the ring plane from the centre of the ship, at 0°, 45° … 315° (φ from +X towards +Y, convention of the ship frame), up to the corners of the view, labelled at 0.9 of the half-height; hidden in PPI; the ring values move to 22.5° (between two rays). Tested and checked on screen. **Mouse rotation** (user: impossible to rotate the view clockwise or anticlockwise): the left drag is a **virtual ball** (Shoemake's arcball, `scene_view.install_arcball`) of radius `tool.display.arcball_radius` = 0.9 of the half-height (D); inside, the scene rolls like a ball under the hand; outside (left, right, above, below the centre), the drag rotates the view around the line of sight; the camera rotates around the pivot; Shift / Ctrl + drag, the wheel, the right button, the click and the double-click unchanged. **Correction (user: abrupt switch from in-plane rotation to roll at the edge of the circle)**: **Bell**'s ball instead of Shoemake's (sphere up to d² = r²/2, then a hyperbolic sheet z = r² / 2d that joins it without a break): the roll grows progressively moving away from the centre; tested (no jump of the projected point from one pixel to the next, roll dominant at the right edge). Installed in the simulator's views and, with the user's agreement, in the views of the Mission preparation and of the Results (`SceneView`); built on pyvista's own style (its release observers, including the moving of labels, remain valid); tested by simulated drags (roll to the right of the centre without changing the viewing direction, rotation of the scene at the centre without roll).

**Simplified window (B14, user, 29 October 2026, replaces the B13 banner, still judged complex)**: fewer visible commands, each one where it acts. A single header line: the ☰ menu (the files of the displayed mode: mission = Import JSON/CSV, greyed out when the mission is locked, Export JSON, Export CSV; scenario = New, Open, Save, Save as, Export mission at t, Record run (the former « Run », which writes the log), Open run; results = Export JSON, Export CSV), the choice of mode (Mission preparation, Scenario, Results closable after a calculation) and the main action of the mode on the right (« Calculate », which validates first: the « Validate » button is removed; « Propagate » only when the scenario exceeds `tool.display.sim_auto_max_cells`, the propagation being otherwise always automatic: the « auto » box is removed). The display commands are in a panel on the 3D view (`ui/suite/controls.py`, `Overlay`), top right corner: scenario view = global or ship view, centre on, Recentre, info, « Layers » menu (labels, vectors, trails, events, and the ship view options, present only in ship view); preparation and results views = Frame, « Layers » menu (face zones, volumes Show all / Hide all, 1:1 scale, Background, Scale axes, altitude), plus « Colour by » in the results. Elements are added with « + » above the scenario tree and the sector list, duplicated or deleted by right-click and the Delete key. Monte-Carlo and the check of an advice return to their sections of the results. Status bar: file name, validation, propagation state. Shortcuts Ctrl+N / O / S / Shift+S on the mode's document. Next steps proposed: (2) the mission preparation as a tree and properties (advanced fields collapsed), (3) the results as a state of the mission, marked stale on modification instead of the lock (to be validated by the user). Along the way (B13): `ResultsTab._build_ui` read an undefined `mission` variable (crash when opening the results), fixed; `tool.display.scenario_layout` and the « classic » layout removed. Tested (organisation of the Scenario tab) and checked on off-screen captures.

**Mission preparation as a tree and properties (B15, 29 October 2026): tried then removed** at the user's request (« less readable than the old one »): the mission preparation keeps its layout (3D view on the left, group panel on the right, sector list with « + », right-click and Delete from B14).

**Merging of the Pmiss and the scenario (phase 6, 29 October 2026): tried then removed from the interface**. Successive trials (single file and three columns, then two tabs sharing one view) judged « mediocre » by the user, who considers that the interface problems come from the workflow: **the scenario leaves the Pmiss tool completely and becomes a separate tool, for now**. Pmiss tool (`main.py`, « Radar mission prep.bat »): mission preparation and results, options column on the left of the 3D view (request from the user), mission files JSON / CSV in the menu, navigation entered by hand. Scenario tool (`scenario_tool.py`, « Radar scenario.bat », `ui/gui/scenario_window.py`): editor and 3D views of the simulator, scenario files in the menu (New, Open, Save, Save as, Export mission at t, Record run, Open run), Propagate in the header when the scenario exceeds the automatic propagation; the mission file cited by the scenario (« mission file ») is drawn in the ship view, even before the propagation, with the face zones in the Layers menu and the sector labels (`SimView.set_mission`), reread when it changes on disk; « Export mission at t » remains the bridge to the Pmiss. Kept for later, outside the interface: `sim/document.py` (single file, conversion of old files, navigation taken from the scenario at `t_nav_s`) and its two tests; `sim/run.py` also reads this format.

**Scenario tool, the user's changes (29 October 2026)**: P1, the properties that apply to the whole file (name, epoch, duration, truth step, seed, navigation errors and log, sky types, central body, mission file) are no longer displayed permanently (the « Time and body » node is removed from the tree): a dialog box opens when the file is created (New..., Cancel creates nothing) and from the menu (« Scenario properties... »); the tool starts on the 3D view alone, with no editor, controls, playback or status, and only New... and Open... active in the menu, until a file is created or opened. P2, rotation of the bodies about their own axes: the Earth (sidereal angle, ICRF Z pole) and the Moon (synchronous rotation, IAU pole) already turned at their true rate; the Sun now turns as well (IAU WGCCRE 2015 elements, `sim.sun_rotation`: pole α 286.13°, δ 63.87°, meridian W = 84.176° + 14.1844° per day since J2000, sidereal period 25.38 days, D), in the global view and the ship view. P3, « range projection » option of the ship view (Layers menu, log and 1:1, PPI rings included): each object has a double in the plane of the range rings, at its drawn distance from the ship (the point of the circle of that radius that is closest: its direction projected onto the plane; on the axis of the plane, towards e1), joined to the object by the arc of the sphere of that radius centred on the ship (all its points at the same distance); in PPI, the plane follows the camera, and so do the doubles. P4, speed of the propagation and of the geometry with 1000 objects and more (the user): load scenario `scenarios/charge_1000.json` (ship in lunar orbit, 10 SHIP with attitude by waypoints, 200 guided RV in 10 groups, 400 decoys and 400 debris in groups, 600 s at a step of 0.1 s); measured: propagation 30.9 s, geometry 4.5 s, ship view frame 69 ms; fixed: cross products and norms of 3-component vectors written by hand (`attitude.cross3`, `norm3`), proportional guidance, appearances, impulses and thrusts in arrays or indexed by instant, positions of the Moon and the Sun once per instant, object noses and RCS of the geometry for all objects at once, trails and colours of the lines of sight of the ship view in one pass; attitudes recorded at the log step (`sim.log_step_s`) and no longer at every truth step (validated by the user: memory). Results identical to the previous version to within rounding (trajectories, impacts and guidance starts bit for bit; miss distances 1e-13 km, aspects 2e-12 deg, RCS 1e-13 dBsm, attitudes at the log instants 4e-14); propagation 10.2 s (lunar 22 objects: 5.7 -> 2.8 s), geometry 0.6 s, ship view frame 7 ms, global view 16 ms. Then numba (the user): `truth/fast.py`, compiled kernels (cached on disk) for gravity (two-body, J2, Singer acceleration, differential attraction of the Moon and the Sun, all lines in one loop), for pointing and for one attitude step (`fast.slew`: anticipation of the motion of the aim point, rotation rate that can still stop on it, rate and acceleration limits, rotation); switch `sim.use_numba` (true, D), the numpy code remaining the path without numba (trajectories identical bit for bit on the lunar scenario between the two paths). Deviations from the starting version: positions 4.5e-13 km, velocities 1.6e-15 km/s, aspects 1.2e-6 deg, RCS 1.3e-7 dBsm, faces, occultations and maskings identical. Propagation: 1000 objects 30.9 -> 4.3 s, lunar 5.7 -> 1.1 s. Then proportional navigation compiled as well (`fast.pn_command` in the forces, `fast.pn_step` for the start, the miss distance and the end): 1000 objects 2.9 s, same deviations. What remains is the object-by-object attitude outside the compiled step (computation of the aim points).

P5, renaming without propagation (the user): a change that concerns only the names of the objects and the groups (and their references: « around » of a group, target of an attitude) renames the displayed run (lines, group members, attitudes, events, lists) without propagating again (`sim_view._renaming`). P6, view options (the user): the choice of the view (global or ship), « centre on », « Recentre », « info » and the « Layers » menu are no longer in a panel over the 3D view but in the playback bar, on a second line below the playback (wrapped onto the next line when the width is insufficient); the choice of the view is a « Global view / Ship view » switch; the layers are visible on / off switches (`controls.Toggle`), grouped under « Layers », « Ship view » and « Zones » (the last two groups in the ship view only), and no longer in a menu; the space bar starts or pauses the playback (window shortcut, with no effect while typing in a field). P7, Info and Events column (the user): the information card (previously a box drawn in the 3D view) and the list of events (previously a panel over the view) are in a column of their own, to the right of the options column and to the left of the 3D view (`SimView.side_panel`, 340 px at the start, `SIDE_PANEL_W`): Info at the top (fixed-width text, without line wrapping), Events below (hidden by the « events » switch), separated by an adjustable splitter; the column is hidden as long as no file is open. P8 (the user): the « info » list is removed from the playback bar; the body whose Info is displayed is chosen only by clicking on it in the 3D view (double-click: the view also centres on it). The tool's file dialogs start from the folder of the current file, otherwise from `scenarios` (`scenario_tab.SCENARIO_DIR`). P9 (the user): the events box is removed; the events are **marks on the playback slider** (`controls.MarkedSlider`), those less than 4 px apart merged into one; on hover, a tooltip gives the details (instant and text, 25 lines at most, « ... and n more »); a click on a mark goes to its instant; the « events » switch is removed. P10 (the user): the « centre on » list is removed: a **double-click** on a body centres the view on it and follows it (objects and OWNSHIP in both views; Earth, Moon and Sun in the global view, by clicking inside their disc on the screen); a double-click in empty space returns to the default centre (central body or ship); a single click displays the Info. P11, **identity of the objects** (the user): `identity` field of each object and of each group (its members take it), among `pending`, `unknown`, `neutral`, `friendly`, `suspect`, `hostile` (`scenario.IDENTITIES`; `unknown` added later by the user, non-cooperative), `pending` by default (decision already taken for the symbology); « identity » list in the form of the object or the group, validated, displayed in the Info (`scenario.identity_of`). **Rule for later (deferred to 6.4)**: a `friendly` object is assumed to be cooperative and shared over the tactical data links (TDL): OWNSHIP knows its position and its kinematic elements; the `pending`, `unknown`, `neutral`, `suspect` and `hostile` objects (non-cooperative; `scenario.COOPERATIVE` = `friendly` alone) communicate nothing over the TDL and are known to OWNSHIP only through its own sensors (detection, tracking, classification).

P12 (the user): the « reverse » playback option is removed (forward playback only; the |< back step remains); no more symbols or emoji anywhere in the interface of the two tools: the ☰ menu becomes the « Menu » button, and validation reads « Scenario valid » or « n problem(s) » (colour kept). **Terminology (the user, 29 October 2026)**: the term **classification** is used for the identity of an object (`identity`: pending, unknown, neutral, friendly, suspect, hostile) and **characterisation** for its class (`class`: ST, GENERIC, RV, DECOY, SHIP, DEBRIS); labels « classification » and « characterisation » in the forms of the scenario tool (the file keys remain `identity` and `class`). P13 (the user): **no repropagation for a change with no effect on the physics**: a renaming (object, group, and their references), the classification of an object or a group and the name of the scenario update the displayed run (Info, labels) without propagating again (`sim_view._renaming`, `NON_PHYSICAL_ITEM_KEYS`, `NON_PHYSICAL_META_KEYS`); the characterisation (class: RCS, dynamics) and any value of the dynamics trigger a repropagation. P14 (the user): the button of the file menu is called « File » (without an arrow), in both tools; the four switches of the responsibility zones (F1 to F4) of the ship view are replaced by a single one, « responsibility zones », for all four; the options of the 3D view (Global / Ship view, Recentre, layers) leave the playback bar and go into the Info column, below the Info box, in a « 3D view » frame, one option per line (title and « Ship view » options in the ship view only). The playback bar now carries only the playback.

P15 (the user): (1) the objects and their geometry (points, trajectories of the global view, trails, doubles and arcs of the « range projection ») are drawn in the **colour of their classification**, that of the frames of the symbology (`[tool.display.identity_colors]` of `radar_system.toml`, the single source read by `sim_view.IDENTITY_COLORS` and `tools/gen_symbols.py`; since 8 November 2026, **MIL-STD-2525C, « medium » set** (the user's decision: strict standard, instead of the set adapted to the dark background): friendly #00A8DC, hostile and suspect #FF3031, neutral #00E200, unknown and pending #FFFF00; suspect = **dotted red** diamond as in the standard (it was orange); rendering unchanged: coloured outline, 28 % fill, light glyph; no legend in the interface, and the merging of nearby data boxes into the multitrack one kept (the user); consistency test); OWNSHIP is friendly (the user) and always drawn in friendly blue, its point, its trajectory and its trail included (`OWNSHIP_IDENTITY`), and the Info states it; the lines of sight keep the colour of the face (or grey, orange); a change of classification recolours without repropagating. The colours by characterisation (`CLASS_COLORS`) are removed. (2) The « PPI rings » option and its code are removed (hard to read in practice): the rings stay in the XY plane of the ship, with the azimuth spokes. (3) « ship axes » switch (common layers): hides the axes carried by the ship, the X, Y, Z axes and the normals of the F1 to F4 panels of the mock-up (with their labels), the ship axes in 1:1 and the attitude triad of the global view. P16 (the user): the ship has a **name** (`ship.name`, « OWNSHIP » by default, `scenario.ship_name`), shown in the tree instead of « Ship », in the labels and in the Info; it is renamed in the ship form (« name » field) without repropagating (`NON_PHYSICAL_SHIP_KEYS`); an object or a group cannot bear the name of the ship (validation); the internal key of the ship in the views is distinct from any identifier (`sim_view.OWNSHIP` = « <ship> »). The attitude targets aimed at the ship keep the `ship` key of the file. P17 (the user): Info box **without horizontal scrolling** (revised later: no line wrapping either, see P20) and **a single piece of information per line**, label then value (`sim_view._kv`, labels over `INFO_LABEL_W` = 17 characters): name, characterisation, classification, t, x, y, z components of the position and of the velocity (one per line), frame, range, radial velocity, face, theta, recorded instant, aspect, RCS S, RCS Ku, occultation, masking, loss of lock; for the ship: name, classification, t, position, velocity, frame, altitude, scalar speed, nose (Z), angular velocity per axis then total, fraction of the Sun hidden. P18 (the user): « About... » item at the bottom of the File menu of both tools: a box in the centre of the window with the attributions of the textures of the Earth, the Moon and the Sun (`controls.TEXTURE_ATTRIBUTIONS`: « Creative Commons Attribution 4.0 International », « NASA »). P19 (the user): the Earth uses the texture `assets/textures/earth2.jpg` (5 400 × 2 700, equirectangular) instead of `earth.jpg` (`sim_view.TEXTURE_FILES`).

P20 (the user): **Info of a celestial body**: a click on the Earth, the Moon or the Sun (global view, or ship view when « celestial objects » is ticked) displays its data, one per line, in the order given by the user: mean radius, circumference, surface area, volume, mass, density, surface gravity, escape velocity, rotation period, rotation speed at the equator, axial tilt, albedo, surface temperatures, absorbed and equivalent dose rate at the surface (μGy/h, μSv/h), atmospheric pressure, composition, perigee, apogee, semi-major axis, mean orbital radius, eccentricity, orbital period and speed, inclination to the ecliptic, satellite of; then population, main industries, total GDP, political affiliation, **left empty pending the TLW 2050 lore**  (t and the altitude of the ship, first added during the implementation, removed at the user's request). Display data only (the physics stays in `[sim.bodies]`), in `assets/celestial_info.json`, short values, sources kept in the file (`_sources`: NASA fact sheets, UNSCEAR 2008 for the doses on Earth, Chang'e 4 LND, Zhang et al. 2020 for the Moon: 13.2 μGy/h, 57 μSv/h); **values proposed during the implementation, to be checked by the user**. Info box **without line wrapping or horizontal scrolling**: the column initially takes the width of the longest possible line (`SimView.side_width`: data of the celestial bodies or `INFO_MIN_CHARS` = 48 characters for the objects and the ship; 753 px on the 2 560 px screen). P21 (the user, revises P17 and P20): Info box as a **two-column table** (label, value; `controls.InfoTable`) in **the font of the rest of the interface** (no more fixed width), tight rows, without line wrapping or horizontal scrolling; **short labels** (objects: charact., classif., pos x, vel x, frame « ICRF / moon », recorded; celestial bodies: radius, circumf., density, gravity, escape vel., rotation, equat. rot. vel., surface temp., abs. dose rate, eq. dose rate, pressure, composition, orbit radius, orbital period, orbital speed, incl. (ecliptic), industries, GDP, affiliation; `labels` table of `assets/celestial_info.json`, units of the doses moved into the values). **Starting widths at just what is needed**: Info column at the width of its widest lines (`SimView.side_width`: data of the celestial bodies and `INFO_WIDEST`, at least the options panel), 422 px; main column at the minimum width of its forms (`minimumSizeHint`, at least `FORM_MIN_W` = 280 px), 390 px, the numeric fields limited to `SPIN_MAX_W` = 110 px (a bound of 10¹² made them ask for 180 px); measured on the 2 560 px window: 390, 422 and 1 726 px.

P22 (the user: too many actions on the left click): in the scenario tool, **camera rotation moves to the right button** (right drag: Bell's virtual trackball, `install_arcball(..., button="right")`); the left button is now used only to select (click: Info) and to centre (double-click); a plain left drag does not move the camera (Shift / Ctrl + left drag keep VTK's panning and rotation); VTK's zoom by right drag disappears, and the mouse wheel zooms; the middle button is unchanged. Views of the mission preparation tool unchanged (left drag). P23 (the user): the Info of an object gives its **closest approach to OWNSHIP** from t onwards: « CPA in » (time remaining before that approach) and « CPA range » (miss distance); instant found on the recorded distances (log step), refined between its two neighbours on the interpolated states (golden-section search, `CPA_REFINE_ITER` = 40); « now (receding) » when the object is already moving away (current distance); « > … s (after the end) » and « < … km » when it is still approaching at the end of the run; kept in cache as long as t remains before the approach. Checked on the lunar scenario: SHIP_1 at 900.0 s and 39.3 m, RV#0 at 1.6 mm (the propagation gives 1.59 mm). P24 (the user): **symbols in the 3D view**: each object is drawn with the symbol of its classification / characterisation pair (`assets/symbols/<classification>_<classe>.png`, `tools/gen_symbols.py`; OWNSHIP: `ownship.png`, in the global view), as square billboards facing the camera, of `SYMBOL_PX` = 28 px on the screen (D, value chosen during the implementation), resized at each camera movement (`_place_symbols`), one textured mesh per symbol (all its objects at once); « symbols » switch (common layers, on by default; off: the coloured points of before); the doubles of the « range projection » remain points. The symbol is also in the Info, next to the name (`InfoTable.set_icon`, 32 px). The session's « symbology » reminder: wiring done; questions settled by the user on 8 November 2026 (strict MIL-STD-2525C « medium » standard, dotted red suspect, no legend in the interface; group symbol: multitracks, P45); what remains is the symbols of the mission preparation view (`ui/suite/scene_view.py`). P25 (the user): the OWNSHIP symbol (double circle) is in **friendly blue** (`gen_symbols.OWNSHIP_COLOR` = friendly colour, instead of white; `ownship.png`, `ownship.svg` and `legend.png` regenerated); the ship view opens by default at **1:1 scale with the range projection** (« 1:1 scale » and « range projection » switches on at the start). P26 (the user): the « 3D view » frame always keeps the greater height of its two states (that of the ship view): the options specific to the ship view, hidden in the global view, keep their place (`setRetainSizeWhenHidden`); the Info box no longer changes height when switching from one view to the other.

P27 (the user): **options of the « 3D view » frame**: « planned trajectory » (common layers, on by default) shows or hides the future trajectory of each body, from t to the end of the run (global view: through the truth states, one in `_path_stride` fixed for the run, `PATH_MAX_PTS` = 400 points at most per body, between the interpolated states at t and at the end; OWNSHIP thicker; ship view: through the recorded instants); it replaces the full trajectories of the global view, the past part being shown by the trails. « trails » carries its **duration** next to it (s, at the start `tool.display.sim_trail_s` = 60 s), in both views. « orbital velocity vector » (off at the start; revised by the user: orbital, it follows the local gravity) draws for each body, OWNSHIP included, **the free fall from its state at t** for the duration next to it (**in seconds**, at the start `tool.display.sim_orbit_vector_s` = 60 s, D, value chosen during the implementation): gravity of the run (two-body, J2, Moon and Sun if `sim.third_body`), without thrust, without guidance or Singer acceleration (`prop.coast`, RK4 at a step of `COAST_STEP_S` = 10 s, between 20 and 200 steps, D), stopped at the surface of the central body, in the colour of the classification; in the ship view (corrected at the user's request: a deviation from the trajectory of SHIP_1, which does not manoeuvre), in the way the view draws a body and like « planned trajectory »: the free fall of the object **minus that of OWNSHIP at the same instant** (balance of forces at t for both), in the ship frame at that instant (its attitude from the run, held at the end of the run beyond it), at the scale of the view (1:1 or log); previously absolute positions minus the position of the ship frozen at t, frame frozen at t: the proper motion of OWNSHIP was added. Checked on `lune_interception`, t = 100 s, 600 s: SHIP_1 at 1.4e-8 km from its true relative path, 1.5e-5 km from the planned trajectory (recorded instants); in the global view, free fall and run identical to within a mm. Checked on `lune_interception` (OWNSHIP without manoeuvre): deviation from the propagation < 1 mm at 60, 600 and 960 s (the straight segment of before departed from it by 2.6, 259 and 656 km). It differs from « planned trajectory » as soon as a body manoeuvres or is guided. The velocity vector of the old « vectors / noses » switch moves to this new switch; the old one becomes « noses » (ship view only). The duration fields are greyed out when their switch is off.

P28 (the user): **realistic sky background** in both views of the scenario tool (`ui/suite/sky.py`): the 9 096 stars of the Yale Bright Star Catalogue, 5th revised ed. (Hoffleit and Warren 1991, CDS V/50, NASA HEASARC copy, down to magnitude 6.5 approximately, J2000), at their ICRF directions (at infinity: the same sky from everywhere in the Solar System); each as a round point, size and brightness following the magnitude (5.5 px for the brightest down to 1.5 px at 6.5; brightness from 1 to 0.5; D, values chosen during the implementation), colour following the B-V index (black-body colours, M. Charity's table, D; 0.6 without B-V). Drawn in a renderer of their own beneath the scene (layer 0 of the window, the scene in layer 1) whose camera takes only the orientation and the view angle of the scene camera: outside the bounds and the clipping plane of the scene, hidden by any body, object or line; global view in ICRF, ship view in the ship frame (the sky turns with its attitude). « plain / skybox » switch (common layers; at the start skybox in the global view and plain in the ship view, the user; each view then keeps its choice): the sky or the plain background of before; « constellations » switch (off at the start, active with the skybox only): the lines of the 88 constellations (d3-celestial, © 2015 Olaf Frohn, 3-clause BSD licence, `assets/sky/LICENSE_d3-celestial.txt`), without names (the user). Data: `assets/sky/stars.csv` and `constellation_lines.json`, produced by `tools/gen_sky.py` from the downloaded files; attributions added to « About... » (`sky.ATTRIBUTIONS`). P29 (the user): **selecting a unit in the tree selects it in the 3D view and displays its Info** (`scenario_tab._select_in_view`, `SimView.select`): the ship, an object, a group through its first member (`<groupe>#0`); the headings of the tree change nothing. The selection (tree or click in the view) is marked in the view by a **white square** around the body, of `SELECT_PX` = 44 px on the screen (D, value chosen during the implementation), facing the camera like the symbols, in both views (none for the Earth, the Moon, the Sun). P30 (the user): **the axes follow the zoom**: the attitude triad of the global view, the ship axes in 1:1 (and their labels) and the noses of the objects in 1:1 keep a constant length on the screen (`TRIAD_FRAC` = 0.03 of the camera distance, referred to the depth of their origin: `_screen_len`), recomputed at each camera movement (`_scaled`, `_place_scaled`, like the symbols) and no longer only at each frame (a zoom while paused left them at their previous size). P31 (the user): **« Recentre » also realigns the view with the reference plane**: in addition to the return to the centre (zoom and viewing direction kept), the roll is cancelled, the **reference plane being the equatorial plane of the central body** (the user): its north pole (`Body.pole`, ICRF; in the ship view, this pole in the ship frame at t) towards the top of the screen; when viewing along the pole, the heading is kept. **View centred on a vessel** (OWNSHIP or an object; the ship view by default, the user): the camera is additionally made **parallel to the equatorial plane of the orbited body**, looking level (heading kept, elevation cancelled, distance kept, log scale included), pole at the top (`_on_vessel`); when centred on the central body, the Earth, the Moon or the Sun, the elevation is kept. Checked on `lune_interception` (global and ship views, OWNSHIP and SHIP_1): view · pole < 2e-16, up · pole = 1. P33 (the user): the arc that joins an object to its « range projection » is **dashed**, so as not to confuse it with a trajectory or a trail: one dash and one gap per `PROJ_DASH_DEG` = 4° of arc (dash of 2°), between 2 and 90 dashes per arc (`PROJ_DASHES`, D, values chosen during the implementation), cut into the geometry (VTK no longer has line stippling in modern OpenGL); all the points of a dash remain at the distance of the object.

P34 (the user): (1) « UI size » also acts on **the text of the events** of the global view (appearances, PN launches, impacts); their points keep their size (corrected: the first version enlarged the points and not the text; the events label, with no other reference, dropped out of the weak list of labels to resize: it is kept by the view, `_event_labels`). (2) The label of each body becomes a **data block** (« labels » switch) placed **to the right of its symbol, without covering it** (top left corner of the block at `BOX_GAP` = 0.15 symbol from the right edge, level with the top of the symbol, at the UI scale; followed at each camera movement), one line per piece of data: name, current altitude, orbital speed (relative to the central body); for the objects other than OWNSHIP, in addition: range to OWNSHIP (« rng »), closing speed (« Vc », m/s, > 0 when closing), time before the closest approach (« CPA », « receding » when it is already moving away, « > … s » when it is still approaching at the end of the run) and distance of that approach (« dCPA »). For all the objects at once (1000 and more, 0.2 ms), the approach is taken at the recorded instant of the smallest future distance, refined by the straight-line relative motion at that instant between its two neighbours (`_cpa_all`, cached per recorded instant); the Info keeps the golden-section refinement. Checked on `lune_interception` at t = 100 s: SHIP_1 900.038 s and 39.31 m by both methods; RV#0 18.8 mm against 15.7 mm (impact, under a cm). Still open: the blocks of objects close to one another (a group of RV) overlap each other. P35 (the user): next to « range projection », a **« partial / full »** switch (partial at the start, active with the range projection only): partial, the view of before (objects, doubles in the plane, dashed arcs); **full, only the projected objects are shown, in the 2D plane of the rings**: real objects, doubles and arcs removed; each object is drawn (symbol, data block, line of sight, click, centring, selection) at its projection, same drawn distance, direction projected onto the plane (`_to_plane`, shared with the range projection); trails, planned trajectories and orbital vectors are projected likewise, point by point (a choice made during the implementation, for an entirely 2D view). The noses remain drawn along their 3D direction. P36 (the user: a very slight camera movement could reorganise all the range rings): the step of the rings (1-2-5 in 1:1, steps in decades on the log scale) aimed as closely as possible at a quarter of the visible half-height at the ship; near a rounding threshold (for example between 20 and 50 km, view centred on a distant object), the slightest change in the camera-ship distance made it flip and all the radii changed. The step is now **kept as long as it remains within a factor of `RING_HYST` = 2 of the ideal step** (D, value chosen during the implementation): only the outer rings appear or disappear with the edge of the view; a real zoom changes the step. Checked on `lune_interception` (view centred on RV#8, ideal step placed on the 20 / 50 km threshold, 200 small movements): 2 reorganisations before, 0 after.

P37 (the user): **lunar scenario modified, and guidance towards a target of choice**. Engine: the `pn` manoeuvre takes a `target` field (« ship » by default, an object, or a group member « <groupe>#<k> », not the line itself; validated); the proportional navigation command, its start (instant or distance), the miss distance (`miss_km`) and the end of guidance (opening distance) refer to that target, and only while it exists (`pn_tgt`, kernels `fast.pn_command` and `fast.pn_step` with the line of the target); a group can be launched around the ship (`around`: « ship »). Results of the existing scenarios (lunar with and without numba, load of 1000 objects) identical bit for bit. Editor: « target » in the PN form, « ship » in the « around » list. Scenario `lune_interception` (computed during the implementation, values from the user): the orbit of SHIP_1 is rotated by **20°** (the user) about the direction of its former meeting point with OWNSHIP, then corrected (0.055 m/s, J2 and other bodies) to keep the approach at 39 m around 900 s (plane at 20.00° from that of OWNSHIP; state given as `r_km`, `v_kms`); its 20 RV keep their impulse of 5 000 m/s at 300 s, reoriented per launch to reach OWNSHIP (flight of 71.8 s); **OWNSHIP's riposte 15 s later**: group `RV_OS`, 15 `friendly` RV launched around OWNSHIP at 315 s, dispersion **500 m** (the user) and 20 m/s (that of the SHIP_1 group, a choice made during the implementation), impulse of **6 500 m/s** relative to OWNSHIP (the user: « vélocité communiquée aux RV friendlies », the velocity imparted to the friendly RV) towards the interception of SHIP_1 in free fall (flight of 55.3 s, duration found during the implementation), PN towards SHIP_1 from 315 s. Propagated: the 35 RV pass within 9 cm of their target. Run re-recorded (`lune_interception.npz`, summary). P32 (the user): **« UI size » - / +** in the « 3D view » frame, below the choice of the view: the icons and texts of the 3D view (symbols, selection square, labels: identifiers, range and azimuth marks, sectors, axes, events, celestial bodies) multiplied by a factor among `UI_SCALES` = 75 to 300 % (100 % at the start, D), displayed between the buttons; specific to each view (`plotter._ui_scale`, all the labels of the plotter: `_Labels.rescale`). The event labels of the global view move from `add_point_labels` to `_Labels` to follow this factor. Not concerned: the coloured points (« symbols » switch off), the line thickness, the Info and options columns (Qt).

**Scenario tab, layout** (the user's request, 29 October 2026): at launch, the tree and the forms take the width they need (at least 220 and 340 px), all the rest goes to the 3D view, which alone widens when the window grows (checked with the window enlarged to 5 120 px: 318, 425 and 4 343 px). In passing, a field absent from the file now displays the value that the model will use (navigation constant `sim.pn_n` = 4 instead of 0.1, seed 1 instead of 0, step `sim.step_s`), without writing it into the file.

**Lunar scenario** (the user's request, 29 October 2026): `scenarios/lune_interception.json`. Values chosen during the implementation and flagged: epoch 2050-01-01 00:00 UTC, duration 960 s, step 0.1 s, seed 1; OWNSHIP in a circular orbit at 100 km altitude (a = 1 837.4 km, period 7 067 s), inclination 30°, node 0°, prograde attitude; SHIP_1 on a coplanar orbit with a perilune of 100 km and an apolune of 3 000 km (a = 3 287.4 km, e = 0.441078), perilune placed where OWNSHIP is at t = 900 s (argument 45.844°, initial true anomaly −50.694°), attitude pointed at OWNSHIP; **interception of OWNSHIP by SHIP_1 at t = 900 s** (40 m at closest, relative speed ≈ 330 m/s); at t = 300 s (600 s before), at 190 km from OWNSHIP, SHIP_1 launches **20 RV** (group around SHIP_1, 200 m and 20 m/s of dispersion): impulse of **5 000 m/s** in inertial axes towards the straight-line interception point (flight of 36 s), then proportional navigation (N = 4, limited by the class); closest approaches all under 0.05 m (miss distance from the propagation), then the RV crash into the Moon around 380 s. Test `test_lunar_interception_scenario_loads`.

**Scenario tool, corrections of 29 October 2026 (evening)** (the user's requests): P38, form column: at the default width of the column, the end of the fields (list arrows, up / down buttons) was hidden; each field now stops at the edge of the column and widens with it (minimum width 48 px, `FIELD_MIN_W`), the labels wrap to the next line, so do the rows of buttons, and the « flies attitude waypoints » checkbox has its text in a label beside it; the default width of the column is unchanged. P39, ship view: the logarithmic scale is removed (it distorted the trajectories too much), 1:1 is the only projection, and its button and the parameters `tool.display.sim_ship_view_r` and `sim_model_screen` are removed; the zones of responsibility were drawn only in the log scale, so their button has no effect at 1:1 (open question). P40, options of the 3D view: two columns per section (Layers, Ship view); the layers are the same in both views, and a setting made in one applies to the other (the background is no longer specific to each view); plain background at start-up. P41, halo of the Sun, in both views (ship view: with « celestial objects »): a ring always turned towards the camera, from the solar radius to 3 times that radius (`tool.display.sim_sun_halo_r` = 3.0), at its true size, opacity 0.4 at the edge of the disc decreasing linearly down to 0 (`sim_sun_halo_opacity`), in the colour of the Sun (#e0a800), not clickable.

P42, manoeuvres of OWNSHIP (the user's request): the ship receives a list of manoeuvres like any object (`ship.manoeuvres`; absent = none, so the existing scenarios are unchanged), edited under its form, with the four types (impulse, burn, pn, singer); its PN guidance aims at an object or a group member, never at itself; the PN and the singer are bounded by the acceleration of the class `sim.ship_manoeuvre_class` = SHIP (1 g, tied to that class), and the time constant of the singer is specific to the ship, `sim.ship_maneuver_tau_s` = 20 s (the SHIP class has 60 s); its impulses and burns appear among the events of the playback and of the global view (« ship impulse »).

P43, manoeuvre node (the user's request, on the model of space flight games; `ui/suite/maneuver_node.py`): the impulse or burn chosen in the list of manoeuvres of an object, of a group (its first member) or of the ship appears as a node on the trajectory of the body, at its instant, in the global view and in the ship view (not for the manoeuvres of the ship in the ship view, of which it is the centre, nor in the « full » projection); new frame `pnr` (prograde along v, normal along r x v, radial = X x Y, `truth/propagate.py` `pnr_matrix`), the default frame of new impulses and burns, rtn and inertial remaining possible; six ± handles on these axes, in the colours of the ship's axes (X, Y, Z): when dragged, a handle changes the Δv (impulse) or the acceleration (burn) along its axis at a rate that grows as the square of the drag, `tool.display.sim_node_dv_rate` = 50 m/s per s and `sim_node_accel_rate` = 1 m/s² per s at full stop, the value being kept in the manoeuvre's own frame; the ring slid along the trajectory chooses the instant (starting from the playback time); node size `sim_node_px` (180 px) at an interface scale of 100 %; the box and the node always show the same values; a new impulse or burn takes the playback time. Real time: the complete propagation of the lunar scenario takes 0.8 s (1.2 s with the geometry), too much to follow the mouse; the planned trajectory of the body is therefore recomputed alone at each gesture (`prop.preview_path`: the body alone under the gravity of the run with its impulses and burns, from its last record before the earliest of its manoeuvres, RK4 at the step `sim_node_preview_step_s` = 5 s, less than 1 m of difference from the complete propagation over 900 s in low orbit, about 14 ms per preview), without PN, without Singer and without the influence of the other bodies; the complete propagation replaces it once the gesture is finished (validation of the editor, then automatic propagation of the view). Handles: true 3D segments along their axis, their length on screen decreases when the axis turns towards the camera (correction requested by the user: they all had the same length on screen and were confused with one another); a handle that points away from the camera is smaller (70 %) and darker (55 %), and among superimposed markers a click takes the one in front. A click in the view on another body or in empty space releases the manoeuvre: the node disappears and the list of the editor no longer has a chosen manoeuvre (likewise when another element of the tree is chosen).

P44, impact of the ship (the user's request): its manoeuvres can send it onto the central body (824 m/s retrograde in lunar orbit at 100 km made the geometry fail); the run then stops at the instant of the impact (the radar is lost): last record at the impact, nothing appears after it, event « ship impacts the moon », and the duration of the playback and of the log brought back to that instant; the preview of the node keeps the duration of the scenario, since a corrected manoeuvre can avoid the impact.

P45, multitracks (the user's request): in both views, with the symbols, the objects of the same identity and the same class less than `tool.display.sim_multitrack_px` (30 px) from one another on screen (centre to centre, × the interface scale; step by step, a chain forms a single group; never OWNSHIP) are drawn by a single symbol with a doubled outline (`multi_<identity>_<class>`, `tools/gen_symbols.py`: a second outline at 80 % of the frame, the glyph reduced by as much), at their mean position, with their number below in the colour of the frame; a single data box (« 15 x RV », mean range and closing speed); a click on it shows in Info the list of the members and their range; the selected object is absorbed like the others (the square then surrounds its multitrack); the groups are rebuilt when the zoom changes them; no multitrack when the view shows less than `tool.display.sim_multitrack_off_km` = 100 km of height at its aim point (strong zoom, the user's request), each object keeping its own symbol there. A multitrack shows only its own elements (the user's request): a planned trajectory, a trail and an orbital vector, those of the mean position of its members at each instant, in the colour of its identity; in the ship view a line of sight and a copy for « range projection » (at the centre of the group), and no nose for its members. The event dots of the global view (and their texts) show only the upcoming events: the dot of a past event disappears (the user's request); they are redrawn at each frame, their colour following that of their body. The event bubbles of the playback bar do not open while the indicator is being dragged (button held). Also: the manoeuvre node no longer redraws a released manoeuvre (error at the next camera movement), and the event dots on the trajectories take the colour of their body (its identity).

P46, linked selection (the user's request): a body clicked in the 3D view is also chosen in the tree of the editor (OWNSHIP, the object, the group of a group member, and for a multitrack the group or the object of its first member), the view keeping the clicked body (the clicked member of a group, not its first one); an element chosen in the tree is selected in the view (already the case); a click on a celestial body or in empty space does not change the tree.

P47, orbits of the celestial bodies (the user's request; not for the objects of the scenario): a celestial body selected in the global view shows its orbit and those of the celestial bodies that orbit it (Sun: the Earth; Earth: its own around the Sun and the Moon; Moon: its own around the Earth), each over one period (sidereal month, sidereal year) centred on t, around the place of its parent body at t; the orbit of the central body of the scenario is always displayed (the Moon around the Earth in a lunar scenario, the Earth around the Sun otherwise), the others only on selection.

P48, planets (the user's request): Mercury, Venus, Mars, Jupiter, Saturn, Uranus, Neptune and Pluto. Positions: approximate Keplerian elements from JPL (Standish, tables 2a and 2b, 3000 BC – 3000 AD, re-read on ssd.jpl.nasa.gov on 29 October 2026; Pluto, removed from that page, from the old version of the table, not rechecked), heliocentric, J2000 ecliptic → ICRF, geocentric with the Sun of Meeus (`truth/ephemeris.py`): 0.09 % and 0.00 % at the close approaches of Mars in 2003 and 2018, 0.03 % at the opposition of Jupiter in 2022. Physical data `[sim.planets]` (GM of the planet + moons system, mean radius, IAU WGCCRE 2015 pole and meridian, values from memory, to be checked). Gravity: the planets also attract the objects (`sim.planets_gravity` = true, a differential term as for the Sun); near the Moon, Jupiter gives ~1e-12 m/s² and the others less: OWNSHIP and SHIP_1 move by less than 1 µm in 960 s, the guided RVs by a few mm to 1.8 m (amplification by the guidance), propagation 0.82 → 0.95 s. Display (global and ship views, the latter with « celestial objects »): textured spheres at their true size (not lit: the light of the scene is the Sun seen from the central body), the rings of Saturn textured in its equatorial plane (`tool.display.sim_saturn_rings_km` = 74 500 – 140 220 km, D); a planet whose disc is less than `sim_planet_mark_px` = 3 px in radius on screen is drawn as a dot of its colour with its name (the dot on the sky sphere, beneath the scene); click, Info (sheets of `assets/celestial_info.json`, NASA Planetary Fact Sheet from memory, to be checked), centring; orbits (P47): the selected Sun shows those of the eight planets and of the Earth, a planet its own. The Sun, the Earth and the Moon follow the same rule of the dot and the name below 3 px (the user's request; the atmosphere of the Earth and the halo of the Sun are hidden with their sphere; in the ship view, their usual name only when they are drawn as a sphere).

P49, major moons (the user's request: all of them, and in the propagation, the cost accepted, so that scenarios around them stay correct): 41 moons (Phobos, Deimos; Io, Europa, Ganymede, Callisto, Amalthea, Thebe, Himalia, Metis; Mimas, Enceladus, Tethys, Dione, Rhea, Titan, Hyperion, Iapetus, Phoebe, Janus, Epimetheus, Prometheus, Pandora, Helene, Atlas; Ariel, Umbriel, Titania, Oberon, Miranda; Triton, Nereid, Proteus, Larissa, Galatea, Despina, Thalassa, Naiad; Charon, Nix, Hydra), those that have elements and physical parameters at JPL (Elara, Puck, Portia and Sycorax have none). `[sim.moons]`: mean elements from JPL (ssd.jpl.nasa.gov/sats/elem, read on 29 October 2026; Laplace plane, equator of the planet or ecliptic; a precessing ellipse, not an ephemeris: shape and orientation correct, a phase that drifts with the digits of the period), GM and mean radius (/sats/phys_par). Reading of the table, checked against the known mean motions (1e-4 °/day): the period is sidereal except for Jupiter (that of the mean anomaly); the node regresses (advances for a retrograde orbit); the apsis advances, except for Io and Europa (regression forced by their resonance, chosen by the Keplerian motion with J2); Phobos, Deimos and Triton: period taken from their IAU synchronous rotation (the table gives only 4 to 5 digits of it). Checks: Laplace resonance 180.2° in 2000, 190° in 2050. The planets switch to the GM of the planet alone (the moons separately). Propagation (`sim.moons_gravity`): 51 attracting bodies, lunar 0.82 → 1.04 s, charge_1000 3.6 → 7.0 s. Display: spheres of their mean radius in a colour of their own; Phobos by its shape model (`assets/models/Phobos.obj`, km), its long axis towards Mars (synchronous rotation), its map `phobos.jpg` re-projected in equirectangular from the shape (the coordinates of the model do not form a single map; check: Stickney and Limtoc at the centre seen from 49° W); dot and name below 3 px, but only once separated from its planet on screen (12 px); Info (sheets taken from the JPL tables); orbits on selection (a planet: its own and those of its moons). Actors of the bodies kept in a cache (plotter.actors rebuilt its whole dictionary: one frame 56 → 10 ms).

Textures and models supplied by the user (first pass, 29 October 2026): maps read once, in RGB (Ariel indexed, Deimos with an alpha channel), at 8 192 px wide at most (Ganymede 11 520 px), and loaded only when the moon is drawn as a sphere for the first time; shape models `SHAPE_MODELS` (Phobos: axes of the model permuted, Z long and Y short; Deimos: already in the IAU frame, checked by the rendering, the coordinates of the file turning around Y); longitudes of the maps `MAP_LON`, checked on known landmarks: 0 to 360° E from the left edge for Io (Pele, Loki), Europa (Pwyll, trailing hemisphere), Mimas (Herschel), Enceladus, Tethys (Odysseus), Dione, Rhea (streaks; Inktomi not sharp), Titan (Xanadu), Iapetus (Cassini Regio); 0 at the centre, east to the right for Ganymede (Galileo Regio, Osiris), Callisto (Valhalla), Phobos (Stickney), Deimos; not checked for lack of a reliable landmark (default): Miranda, Ariel, Umbriel, Titania, Oberon, Triton, Charon. Second delivery: models of Amalthea, Thebe, Larissa (Stooke, PDS 2002: km, already in the body frame), of Hyperion (Thomas et al., PDS 2018: chaotic rotation, on its principal axes by convention) and of Iapetus (Schenk 2010: unit radius brought back to its mean radius, Z pole recognised by its equatorial ridge; its longitude 0 is not checked); their references in the About window (« 3D models »). Maps of Amalthea and Hyperion (the map of Hyperion placed in the frame of its model, before the rotation onto its principal axes: its large crater on the deepest basin of the model). Status, conventions and gaps: `Documentation/Textures_et_modeles.md`. Orbits of the bodies (the user's request, « very approximate » near Phobos): each orbit is its own actor (the graphics card draws in single precision around the centre of an actor: with all of them together, that of Phobos, at 2e8 km from the centre of the scene, was drawn in steps of 8 to 16 km), and around t a part of 61 points is recomputed at each frame (the chords of one period in 360 deviated from the true path by 8 700 km for Mars): near Phobos, a step of 3 cm, chords 1.6 m from the path.

P50, any central body (the user's request): a scenario can have as its central body any body of the simulator (Earth, Moon, Sun, the eight planets, the 41 moons): `scn.bodies()` gathers them (GM, J2, equatorial and mean radii, pole); J2 and equatorial radius of the planets re-read on the NASA NSSDC sheets on 30 October 2026 (Jupiter 1.4736e-2, Saturn 1.6298e-2…; radius at 1 bar for the giants); Sun, Pluto and moons: J2 0, since no source read gives it; pole of a moon: the normal to its orbit (synchronous moons), in 2050. Propagation: all the other bodies attract, the Earth included; checked: an orbit of 100 km around Europa stays circular to within a few km under the tide of Jupiter. Geometry: the Sun, the Earth, the Moon, and the central body and its planet (for a moon) as occulters. Radar sky: only the Sun, the Earth and the Moon have a noise and a clutter (types of `[sky.tb_k]` and `[sky.surface]`); the other bodies only occult for now (the user's choice), and therefore do not appear in the sky of an exported mission (mission preparation does not see them mask). Mission export: the navigation accepts any body of the simulator (`radar/rf/frames.py`, their radius). Views: recentred on the central body.

P51 (the user's requests): the global view is lit by the Sun alone, a point light at its centre without attenuation (each body lit from its own direction towards the Sun; the parallel-ray light from its direction seen from the central body lit Jupiter or Phobos from the wrong side), planets, moons and shape models lit, ambient part 0.12 (`BODY_AMBIENT`), no more camera light (dark night sides); the Sun, its halo, the rings and the atmosphere are not lit; the ship view is unchanged (its own set of lights). Layer « all orbits »: the orbits of all the bodies whatever the selection (global view; the fine part of each orbit kept as long as the body stays within its window: 51 orbits, one frame 94 → 19 ms). The « labels » layer also controls the names of the Sun, the planets and the moons (their dots remain). Orbits in the dominant colour of their body (the user's request): of the eight colours of its map (median cut), the most frequent among those that are coloured and cover at least 20 % of the map, otherwise the most frequent; an almost grey map (that of the Earth, `earth2.jpg`, and the radar map of Titan) gives way to the body's own colour (blue, orange); lightened up to 170 on its strongest component so as to be seen on the black. A click on both a planet and its moons (their discs or their dots within 15 px) chooses the planet (the user's request); a moon separated from its planet on screen is chosen alone. Data blocks of the objects and names of the celestial bodies in the same font size (`DATA_FONT` × the interface scale; the names of the bodies were smaller in the global view).

A more realistic Sun (the user's request, choice of « warm white + dark limb » and « glare »): the disc in the white of the photosphere (255, 244, 234; ~5 772 K), the granulation of its map kept as variations of at most 15 % towards orange (no more grey); centre-to-limb darkening I(μ) = 1 − u (1 − μ), u = `tool.display.sim_sun_limb_u` = 0.6, by a disc turned towards the camera in front of the Sun (at the radius of its outline, repositioned at each camera movement); the halo as a warm white glare up to `sim_sun_halo_r` = 4 radii, opacity `sim_sun_halo_opacity` = 0.7 at the edge decreasing exponentially (`sim_sun_halo_scale` = 0.7 radius) down to 0 (the old halo: 3 radii, 0.4 linear, amber). The sizes of the old interface scale of 150 % are taken as the new base, displayed as 100 % (the user's request: 100 % too small): symbols 42 px, selection square 66 px, manoeuvre node 180 px, multitrack threshold 30 px, data blocks and names of the bodies 15 pt, rings, rays and events 14 pt . The data block of the objects is to the right of the selection square and no longer of the symbol (the square partly covered it when the object was selected). Maximum zoom-out (the user's request: the whole solar system, not much more): the half-height of the view at most `tool.display.sim_max_view_margin` = 1.1 × (from the aim point to the Sun + the farthest aphelion, that of Pluto, 49.3 AU), that is ~55 AU around the Earth (instead of 2e13 km). « Recenter view » button (a button, without an icon). Frames-per-second counter at the top right of the 3D view: the renders of the last second (« - fps » when the view is not redrawing: it is redrawn only on a change). Zoom-in (the user's request, 30 October 2026): no more bound tied to the rings (`sim_min_ring_km` removed); the camera at the closest at `tool.display.sim_min_camera_m` = 50 m from the aim point, whatever it is (ship, body, object), in both views; rings below 1 km labelled in metres; tolerance of the near clipping plane lowered to 1e-15 of the far one (otherwise, with the orbit of Pluto drawn, the near plane fell at several km and cut the model; the counterpart: at the closest, the depth of distant bodies loses its precision). The ship model also in the global view, at the position and with the attitude of OWNSHIP, the symbol remaining displayed. Ship view: « array lines » checkbox (ship-object lines in the colour of the panel that tracks it), on by default. Names of celestial bodies hidden behind the sphere of another body (both views). Lines distinguished (the user's request): trails fading towards the past (`sim_trail_alpha` 0.9 → 0), planned trajectories in dashes that are constant on screen (`sim_planned_dash_px` 8 / 6 px), orbital velocity vector lightened (`sim_vel_white` 0.5) with an arrowhead (`sim_vel_arrow_px` 12 px), projection arcs in fine dots (`sim_proj_dot_px` 2 / 4 px) so as not to be confused with the dashes; dashes and arrows recomputed at each camera movement. Symbol of OWNSHIP at the centre of the ship view.

**Third view, « Orbital view »** (beside « Global view » and « Ship view », three buttons): the ship view in the local orbital frame of OWNSHIP (pnr: X prograde, Y normal, Z radial; rings in the local horizontal plane, azimuth 0 towards the front); the model, its axes and the mission volumes turn with the attitude, and the objects keep their azimuth when the ship turns; the sky now turns only at the rate of the orbit. The pairing panels remain computed in the ship frame. Azimuths of the orbital view as a heading: 0° prograde, 90° to the right of the trajectory seen from the zenith (−Y), clockwise; default camera at the zenith, 0° at the top of the screen, free afterwards. Any switch of view resets the view to its default placement (default centre, default camera). Default display settings (the user's request): planned trajectories and trails (60 s) on, orbital velocity vector on (`sim_orbit_vector_s` = 180 s, previously 60 s and off), « array lines », zones of responsibility, ship axes and nose off. Titles of the options menu: « General display options » (formerly « Layers ») and « Ship/Orbital view display options » (formerly « Ship view »). Symbols drawn closer to the camera on their line of sight, by the radius of the model (same place on screen): that of OWNSHIP stays visible on top of its model at the closest. Data blocks of the multitargets: CPA and dCPA of the member passing closest to OWNSHIP.

**Scenario tool, action list of 30 October 2026** (the user's request): P52, the attitude waypoints and the manoeuvres now form a single « Actions » box (`ActionList`, `ui/suite/scenario_tab.py`), read as the chronological sequence of what the ship does: one line per action with its time (s, playback time), its type and its parameters; the add buttons and « Remove » below, then the form of the chosen line. Without a time known in advance, an action shows « - »: the random manoeuvre (the whole run) comes first, and the guidance triggered by a distance at the end. The JSON format does not change (`attitude` and `manoeuvres` remain two lists). The « flies attitude waypoints » checkbox of the SHIP and RV objects disappears: « + attitude » creates the first waypoint, and removing the last one restores the default attitude of the class. The ship always keeps its initial attitude.

**3D views and central body, 30 October 2026** (the user's requests): P53, logarithmic depth in the whole scene (`LOG_DEPTH_*`, `ui/suite/sim_view.py`): no near plane suits both the ship at 50 m and Saturn at 60 000 km, and the rings went through the planet at strong zoom. P54, changing the central body places OWNSHIP on a direct circular orbit in the equatorial plane of the body, at `sim.new_body_orbit_radii` (1.5) equatorial radii (`scn.equatorial_orbit`); the previous orbit is replaced, and the objects do not move. P55, labels (bug reported by the user): at strong zoom they jittered around their object, their points being in single precision (a default of `vtkPoints`: a step of 31 m at 384 400 km); they switch to double precision (`_Labels`, `ui/suite/sim_view.py`), the symbols already being so. P56, playback blocked (the user's request): as long as the validation of the scenario reports a problem, the Play button is greyed out, the Space key has no effect and a playback in progress stops (`ScenarioTab.validated` → `SimView.set_valid`); stepping and the slider remain active on the last run. P57, propagation on loading (the user's request): a scenario that is created or opened is propagated at once, whatever its size (`SimView.propagate_loaded`); `sim_auto_max_cells` now decides only the propagation after a modification; a scenario that has problems is not propagated; closing the window first stops the computation in progress (`stop_background`). P58, smoothness of the playback (the user's request: 10 fps on `jupiter_opposition`, 309 objects, orbital view at x10; at least 30, ideally 60; measurements on an RTX 4080, window 1500 x 920): 40 of the 48 ms of computation of a frame came from the planned trajectories of the ship and orbital views, reconverted record by record at each frame; they switch to the grid of the trajectories of the global view (`_path_stride`, 400 points at most over the run), computed once per run and per view, the records up to the next grid point remaining computed; `_poly` keeps the actor when only the lines change (dashes); texts of the data blocks refreshed at most every `tool.display.sim_box_text_s` = 0.2 s during playback, their places at each frame; motionless labels not rebuilt; following a body: a single pass through `_on_camera` per frame instead of three; `_bodies_at` once per instant, and moons rotated only when they are displayed. `sim_fps` goes from 20 to 60, `MIN_IDLE_MS` from 15 to 1 ms. Result, real playback at x10: orbital view 69 frames/s, global view 47. The orbital vector (1.3 ms) and the CPA (0.4 ms) were measured and did not warrant a change. Fixed along the way: the depth replacement of P53 broke the shader of the spherical points, and the points of « range projection » were no longer drawn (a compilation error at each frame); these actors write their depth at the end of the shader.

**Profiles of the 3D views, 30 October 2026** (the user's request): P54, the Global, Ship and Orbital buttons each carry their colour permanently (blue `#2f7fd1`, green `#2e9e5b`, orange `#d9822b`), pale when the view is not displayed (`tool.display.sim_view_button_idle` = 0.25, D), full when it is. The switches of the view take the colour of the displayed view when they are on (`Toggle.set_on_color`), and grey when they are off. Each view has its own settings: all the layer switches and the durations of the trails and of the orbital velocity vector; UI size remains common. This replaces « one setting for all the views » (29 October 2026). Starting profiles: `[tool.display.view_global]`, `view_ship` and `view_orbital` of `radar_system.toml`, which replace `tool.display.sim_trail_s` and `sim_orbit_vector_s` (`trail_s`, `orbital_vector_s`); they carry the three profiles given by the user (Global: skybox, all orbits and ship axes on, trails off; Ship: skybox and celestial objects on, trails off; Orbital: ship axes on, planned trajectory, trails and mission volumes off, orbital vector over 600 s, range projection in full). The settings that the user did not mention keep their previous values (Global: the hidden options and the trails at 60 s). The changes last for the session, without a user file. On a switch, `SimView.set_view` reads the state of the view being left (`_read_profile`), applies that of the view being entered without signals (`_apply_profile`), then redraws only once. Along the way, the duration of the orbital vector is no longer greyed out at start-up while its switch is on.

**Values of the rings, 30 October 2026** (the user's request): P55, in the Ship and Orbital views, the value of each ring is written twice, near its crossings with the azimuth lines 0° and 180° (`_update_rings`), instead of once at 22.5°; an offset of 0.02 half-height beside the line (`RING_LABEL_OFF`, D).

**Recenter view in the Orbital view, 30 October 2026** (the user's request): P56, the button brings the camera back onto OWNSHIP even if another body was centred, seen from the zenith, 0° at the top and 90° to the right, the zoom kept (`SimView.recentre`). In the Ship view, it returns to the starting view (`_ship_home`: iso view, framed on the farthest object, on the ship), which replaces the alignment on the equator of the central body. Global view unchanged.

**Mouse rotation, 30 October 2026** (the user's request): P57, turntable rotation replaces Bell's virtual trackball, whose drags made the view roll far from the centre and whose intensity depended on where the click was made (`install_turntable`, `ui/suite/scene_view.py`, views of Mission prep, of the results and of the simulator). Horizontal drag: azimuth around the vertical of the view (pole of the central body in Global, ship Z in Ship, radial Z in Orbital, Z of the displayed frame in Mission prep). Vertical drag: elevation around the horizontal of the screen, stopped at the poles. A single speed everywhere: `tool.display.mouse_turn_deg_px` = 0.25°/px, which replaces `arcball_radius`. Roll remains available with Ctrl + left drag. The Global view starts and reframes level with the pole of the central body.

**Smooth mouse rotation, 8 November 2026** (the user's request): the view turned in jumps of a whole pixel at each mouse event, hence a jagged movement. The drag now accumulates in a floating-point remainder, and a timer of about 120 Hz (`TURN_TICK_MS` = 8 ms) applies at each step the fraction 1 − exp(−dt/τ) of it, measured on the elapsed time, and therefore independent of the display rate. τ is `tool.display.mouse_turn_smooth_ms` = 40 ms; 0 restores the old immediate behaviour. The total angle is unchanged (0.25°/px), and the stops at the poles are applied at each step. `scene_view.flush_turn` completes the drag at once for the tests.

**Orbits without flicker during rotations, 8 November 2026** (the user's request): the orbits of the bodies flickered when the view turned. Measured cause: drawn at opacity 0.7, they went through VTK's order-independent transparency (OIT, active by default), which renders outside the multisampling (MSAA ×8) of the window. The result was one-pixel steps without anti-aliasing (a single grey level across the line), which jumped by one pixel at each rotation step. The orbits are now opaque, in the colour of their body already blended at 70 % with the black background (`_orbit_line_color`, `ORBIT_ALPHA`). On black the appearance is the same, and MSAA smooths them: 8 grey levels instead of 1. Off-screen measurement (rotation of 0.05° per frame, whole solar system): abrupt pixel jumps halved (2791 → 1387 px per frame; 471 → 136 near the Earth). Disabling OIT for the whole view would have the same effect on the lines, but would introduce ordering defects in the translucent volumes: rejected.

**Live reprojection: only what a modification touches, 8 November 2026** (the user's request): at each modification of a manoeuvre, all the objects seemed to be reprojected, and slowly. Measurements: the vectorised propagation costs almost as much for 37 bodies as for the ship alone (×1671 against ×2035 real time; ×181 against ×1956 for 1011 bodies), the geometry as much as the propagation (≈ ×1280), both in the same thread. During a drag, the front restarted from the checkpoint before the node every 0.5 s and advanced only a few hundred seconds before being relaunched. (A) `sim/live.affected_rows(old, new)`: the bodies whose trajectory (and attitude) can change, that is the modified bodies and, by closure, those that read them: PN target, group reference (`around`), ship for a relative state (its trajectory and its attitude), targets of an attitude (which moves only the attitude). A modification of the step, the epoch, the seed, the duration or the central body touches everything (None). The rule does not look at the instants (cautious). The other bodies keep their trajectory to the bit (lunar and Jupiter scenarios, test `test_affected_rows`). The view keeps the last complete run (`_base`); as long as the new run is not finished, the planned trajectories of the untouched bodies are extended beyond the front from that run (`_ahead_of`), in the global view, and in the ship view when neither the trajectory nor the attitude of the ship changes. Only the touched trajectories grow back from the front. This relaxes the rule « two runs never mixed on screen » for these bodies only, whose data are identical. The lunar scenario is fully coupled (the 35 RVs pursue the ship in PN): modifying the ship or SHIP_1 there touches 36 bodies out of 37. Jupiter: 61 out of 310. (C) During a drag of the manoeuvre node, the front is no longer notified: only the preview of the body follows, and the front starts on release (`DRAG_SENDS_FRONT = False`; True restores the old behaviour). (B) recomputing only the touched bodies in the front: to be decided after measurement.

**Name of the scenario tool, 30 October 2026** (the user's request): P58, « Radar scenario » becomes « Mission Scenario Editor »: launcher `Mission Scenario Editor.bat`, window title, About, error box (`install_error_dialog(tool)`). `scenario_tool.py` and `ui/gui/scenario_window.py` keep their file names.

**Icon of the Mission Scenario Editor, 30 October 2026** (the user's request): P59, a blue planet, its orange orbit and a green manoeuvre node from which the edited trajectory starts, in the colours of the three 3D views (`tools/gen_app_icon.py`, `assets/icons/`). It appears in the title bar and the taskbar (`scenario_tool.py`, its own application identifier). Since a `.bat` cannot carry an icon, the launcher is an `.exe` that embeds it (see P68).

**Rings hidden by a body, 30 October 2026** (the user's request): P60, in the Ship and Orbital views, the part of a range ring hidden by a celestial body is drawn dotted (`tool.display.sim_ring_hidden_dot_px` = 3 and 4 px, D), in the colour of the ring. The depth test does not say where a ring is hidden: the hidden part is computed geometrically (`_occluded`, `SimView._hidden_arcs`), with the bodies as spheres, including the irregular moons, and the ends of each arc refined by bisection. The dots are brought back halfway to the surface on their line of sight: same place on screen, in front of the body. The azimuth lines are not concerned.

**Labels, 30 October 2026** (the user's request): P61, « labels » is split into « celestial labels » (names of the celestial bodies) and « object labels » (data boxes of the objects, and names of the mission sectors, D), with a partial / full choice. Full: the whole box. Partial: the ID, the distance and the Vc; OWNSHIP then has only its name, and a multitrack keeps its count, its distance and its Vc. Three settings per view: `celestial_labels`, `object_labels`, `object_labels_full`, all on in the three profiles (`object_labels_full`: D).

**Columns of the view options, 30 October 2026** (the user's request): P62, the two sections share a single grid of two equal columns; the framed pairs (« object labels », « range projection ») take a whole row; each switch starts at the same place in its cell, and the durations and the partial / full choices are aligned. « skybox » becomes a simple switch (off: plain background), without the word « plain » on the left. In both pairs, the partial / full switch is in the second column, aligned with its switches, with « partial » written just before it; the frame spans the whole row.

**Projection inside a body, 30 October 2026** (the user's request): P63, the copy of an object in the plane of the rings and the arc that links it to the object remain displayed when they are inside a celestial body or hidden by it (`SimView._in_front`, the same procedure as P60, recomputed at each camera movement). In range projection full, the symbols are treated in the same way.

**« events » switch, 30 October 2026** (the user's request): P64, when off, it hides the event marks and their texts in the 3D view (Global view, the only one that draws them); the marks of the playback slider remain. Setting `events` per view, on by default (D).

**Propagate button, 30 October 2026** (the user's request): P65, the button moves from the header to the status bar, between the validation status and the propagation text with its progress bar. It is always visible, greyed out unless the user has to act: a valid scenario beyond `sim_auto_max_cells`, modified since its last propagation, with no computation in progress (`SimView._update_prop`). A failed propagation reactivates it. Its tooltip, visible also when it is greyed out, states that it is only for large scenarios after a modification.

**Playback and size buttons, 30 October 2026** (the user's request): P66, the playback button shows the standard play and pause symbols (Qt icons) instead of the words « Play » and « Pause », with a tooltip; « - » and « + » of « UI size » become real bordered buttons, `UI_BUTTON_PX` = 28 px wide (D). The `|<`, play / pause and `>|` buttons have the same size, `PLAY_BUTTON_PX` = 40 px wide (D).

**Rotation around the centre of gravity, 30 October 2026** (the user's request, V6.36.0): P67, the ship turns around its centre of gravity and no longer around the barycentre of the antennas. The CG is fixed as a first approach, on the axis, at 50 % of the length, under the four laser turrets: `ship.model_cg_z_m` = 0 m (V), that is 59.298 m behind the antennas (`repoint.LEVER_M`, `environment.ARRAY_FROM_CG_M`). The OWNSHIP point (orbit, displayed position, navigation) is the CG. Antennas: `r_CG + R·d`, `v_CG + ω × R·d` (`truth.geometry.array_state`); distance, radial velocity, directions, occultation and Doppler of the bodies start from the antennas. A « relative » object remains placed from the CG. Ship and Orbital views: the origin is the CG; the rings, the azimuths, the axes, the OWNSHIP symbol and the displayed distances are around it, the model turns around it, and only the lines of sight and the volumes start from the antennas (`SimView._array_view`). Global view: the model turns around the CG. `Geometry.range_km` remains the distance seen by the radar, from the antennas. Mission model: at the limits of the file (30 °/s, 15 °/s²), the antennas reach 31.0 m/s and 22.5 m/s²; this motion is assumed to be compensated in phase by the navigation (D), and only the remaining error costs a loss: `e² = L²(σ_att² + (σ_ω·âge)²) + (αL/2)²·Var[τ²]`, τ uniform between the latency and the maximum age of the message (a constant error costs nothing), `φ = 4π e/λ`, loss `10 log10 exp(φ²)` at the top of the band, `nav_lever` in the band losses (D). Values: e = 0.54 mm, 0.46 dB at 14.5 GHz, 0.02 dB at 2.93 GHz, sized for the worst case like `nav_pointing`.

**Organisation of the folder and launchers, 1 November 2026** (the user's request): P68, `V1/` now contains only `Mission Scenario Editor.exe` and `Radar mission prep.exe` and `app/`, which receives everything else; the commands are run from `app/`. A `.lnk` shortcut is not suitable: the path of its icon is absolute (a relative path is ignored by Windows, as a trial showed), so the icon disappears on another machine or in another folder. The two `.exe` files (`tools/launcher.cs`, built by `tools/gen_launchers.py` with the C# compiler supplied with Windows) embed the icon, launch the `.bat` of their name in `app/` and pass on the files dropped onto them; they are versioned and contain no machine path. To be rebuilt if the icon or `launcher.cs` changes. Unsigned binaries: SmartScreen may warn at the first launch of a downloaded copy. The `.bat` of the Mission Scenario Editor no longer writes a shortcut. No icon yet for the mission preparation.

**Names of the launchers and icon of the mission preparation, 10 November 2026** (the user's request): « Radar mission prep » becomes « Radar Mission Preparation » and « Mission Scenario Editor » becomes « Scenario Editor » (`.exe` at the root, `.bat` of the same name in `app/`, `tools/gen_launchers.py`, title of the dialog boxes of the `.bat` files). The mission preparation has its icon (`tools/gen_app_icon.py`, the same frame and the same colours as that of the editor: the ship seen from the side (from +Y), tilted by 45° with its volumes, nose towards the top right, very simplified from the proportions of the 3D model (hull radii exaggerated), with its stepped lateral radiator wings (outline of the model), its truncated aerospike engine at the rear (profile of the model, length exaggerated ×2.5), the F1 and F3 panels in profile at their station, tilted by 25° towards the nose, each with its search volume in the colours of the faces, and F2 seen from the front on the hull; details removed at small sizes), `assets/icons/radar_mission_preparation.ico`; that of the editor is renamed `scenario_editor.ico` (drawing unchanged). The icon of the mission preparation is also used for its window and the taskbar (`main.py`, its own application identifier). The titles of the windows, of the « About » boxes and of the installation messages follow the new names (« Radar Mission Preparation », « Scenario Editor »; application identifier of the editor `TLW.ScenarioEditor`).

**Alignment of the mission preparation with the scenario editor and loading of a scenario, framing of 10 November 2026** (the user's request, all validated): scope A (black background of space and starry sky), B (« 3D view » options panel in sections on two columns, « Recenter view », « UI size »), C (rotation with the right button, the left one left free for selection) and F (a real mission file: New / Open / Save / Save as, name and « * » in the title, alert if not saved; CSV as import / export; Ctrl+S of the results unchanged), through **shared components** between the two tools; then loading of a computed scenario (`.npz` log) as a use case of the mission preparation: S1 navigation and sky taken from the scenario at instant t (slider, t = 0 by default; link saved in the mission, relative path and t; log missing or with another parameter fingerprint: computation offered, otherwise loading with an alert; navigation read-only while linked, « Unlink » button; changing t = modifying the mission), S2 objects of the scenario at t in the view of the mission preparation (MIL-STD symbols, reduced data box: name, class, distance, radial velocity, face; switches « Scenario objects », « Trajectories » over t ± Δt with **Δt = 60 s**, « Labels »; also in the Results tab), then S3 (geometric coverage check, framed separately). Stars only when the mission has a navigation (ship frame); lunar « Background » sphere kept as an option; panel at the top of the left column, without view profiles. A scenario is only a use case: it does not replace the threat classes (mean values). Passes V1, V2, V3, S1, S2, one commit each.

**Pass V1 (10 November 2026)**: common module `ui/suite/view3d.py`: background and text colours (`space_background`, `BG_COLOR`, `TEXT_COLOR`), options panel (`row`, `pair`, `title`, `options_grid`, `recenter_button`, `UiSize`, `apply_ui_scale`), labels at 3D points that follow the interface size and disappear behind the camera (`Labels`, moved from `sim_view._Labels`, identical), rotation of the two tools (`install_rotation`: turntable with the right button on `scene_view.install_turntable` and `lock_pivot`). `ui/suite/sim_view.py` moves onto it with no change on screen (old names kept as aliases: `_Labels`, `_row`, `_pair`, `_title`, constants).

**Pass V2 (10 November 2026)**: the 3D view of the mission preparation (`ui/suite/scene_view.py`, Preparation and Results tabs) on the common components: black background of space and stars in the ship frame of the mission's navigation (none without navigation; constellations as an option); « 3D view » panel at the top of the side column (Preparation: left column; Results: column of the tables, with « Colour by ») in place of the « Layers » menu above the view: « Recenter view » (default view in the chosen frame, or in 1:1 the view of all the volumes), « UI size », switches by sections on two columns (areas of responsibility F1 to F4, volumes « Show all » / « Hide all », scale: 1:1, graduated axes, lunar background and altitude, ship / ICRF frame, stars); rotation with the right button like the editor, the left one kept for moving the labels and, later, selecting; all the labels of the view (axes, face normals, ICRF axes, axes in km, sectors) follow the interface size; outlines of the areas in light grey (readable on the black).

**Pass V3 (10 November 2026)**: the mission preparation has a real mission file, like the editor: File menu « New... », « Open... » (JSON), « Save », « Save as... », « Import CSV... » (mission without a file, not saved), « Export CSV... »; Ctrl+N / O / S / Shift+S on the mission file (Ctrl+S still exports the results in the Results tab); file name and « * » in the window title and the status bar; « modified » = the mission on screen differs from the last one saved or opened (comparison of the content, not a flag per field); « Discard the unsaved changes? » before New, Open, an import and the closing of the window; New / Open / import refused while the results are open (mission locked), Save allowed. Shared components (`gui/controls.file_title`, `confirm_discard`): the scenario editor uses them too and now also asks for confirmation on closing if unsaved changes remain.

**Pass S1 (10 November 2026)**: a scenario of the editor as a use case of the mission preparation (`ui/suite/scenario_link.py`, « Scenario (use case) » group above the navigation, File menu « Load scenario... »): the mission preparation reads the run of the scenario (log `<stem>.npz`, `sim/run.py`), never propagates it; run missing: computation offered (`python -m sim.run`, separate process, progress bar, like « Record run... »); run out of date (scenario modified since, or another parameter file: fingerprint): recomputation offered, otherwise used as it is with an alert; slider and box for the instant t (step of 0.1 s, t = 0 on loading) and UTC date; the navigation (attitude, orbit, central body) and the sky of the mission = those of the scenario's ship at t (`engine.Navigation.message`, `engine.sky_at`, like `mission_at`), sky / navigation alerts displayed; navigation form read-only while linked; « Unlink » keeps the navigation and the sky of the displayed instant, editable; the link is saved in the mission under `scenario_link`: {`path` relative to the mission file (forward slashes), `t_s`} (key ignored by the optimizer); on reopening, the scenario is read again and the instant restored, the saved navigation kept as it is; changing t modifies the mission (« * », results to recompute; commands greyed out while the results are open).

**Pass S2 (10 November 2026)**: the objects of the linked scenario in the 3D view of the mission preparation, Preparation and Results tabs (at the same instant t as the mission): MIL-STD symbols (identity and class, component shared with the editor: `view3d.symbol_path`, `billboard`, `SymbolLayer`, `IDENTITY_COLORS`) placed on the unit sphere at their direction seen from the ship, in 1:1 at their distance (km); state at t interpolated linearly between two records of the run (direction renormalised, distance, radial velocity; face of the nearest record); trajectories over t ± `tool.display.pmiss_scenario_trail_s` = 60 s (user) in the colour of the identity, as great-circle arcs on the unit sphere (step of 2° at most, D: a straight segment went through the sphere), as straight segments in 1:1; names to the right of the symbols; a left click on a symbol (without dragging): its data box (name, class, identity, distance, radial velocity, face); « Scenario » section of the panel: « objects » and « trajectories » on, « labels » off by default (D), greyed out without a scenario; the objects follow the t slider without waiting, the navigation after 150 ms. Measurements (desktop): lunar scenario 36 objects immediate; `TEST_MAX_LOAD` 1 010 objects about 240 ms per instant (the slider stutters with a thousand objects).

**Numba cache and end of the tests, resolved (10 November 2026)**: (1) the cache written by `test_sim.py` run in parallel (pytest-xdist, 6 processes, `pytest.ini`) made `python -m sim.run` crash (access violation in `propagate._rk4_compiled`, 3 times out of 3), whereas the one written by the same suite in sequence did not, nor did an emptied cache, nor two simultaneous runs: several processes writing different compilations at the same time into the same numba cache make it inconsistent. Fix: `tests/conftest.py` gives each test process its own cache (`NUMBA_CACHE_DIR` = `tests/.numba_cache/<gw0..gw5 | main>`, outside the repository, excluded locally); the tests never write into the tools' cache any more (checked: application cache unchanged after the parallel suite, lunar run afterwards without error). (2) in sequence, pytest did not end after « passed »: the exit hook `sim_view._stop_workers` set `cancelled` on the editor's preview thread (`_PreviewWorker`, created when the node is dragged), which does not read it and waits for its next job on a condition, and then waited for it endlessly; it now calls its `stop()`. The same defect kept the editor's process alive after its window was closed as soon as a node had been dragged. Checked: suite in sequence ended on its own (69 passed, 26 s); usual parallel suite 71 passed.

**Frames of the two tools, harmonised (10 November 2026, the user's decisions)**: already common: the ship frame (Z the nose, faces F1 to F4 at φ = 0, 90, 180, 270°, `radar/rf/frames`, `optimizer.face_of`), the navigation message exchanged (quaternion ship → ICRF, r and v in ICRF axes from the central body; the simulator propagates in ICRF and converts the inputs into equatorial axes on entry), the RTN (X radial, Z = r × v). They differed in: « inertial » (mission preparation: ICRF; editor: equatorial axes of the central body, decision of 1 November), the orbit entered (ICRF / equatorial), the attitude angles (mission preparation: 3-2-1 on ICRF or RTN; editor: yaw about Y, pitch about X, roll about the nose, on the orbital frame, nose prograde at 0), the inertial view (ICRF / pole of the central body); identical around the Earth, the lunar equator is at 23.46° from that of the ICRF. Retained: the ICRF remains the exchange format (message, files); for the operator, the editor's conventions: **H1** orbit of the navigation form of the mission preparation in equatorial axes of the central body (converted to ICRF in the message); **H2** attitude angles of the mission preparation in the editor's convention (`sim/attitude.euler`), references « orbital » and « equatorial » (`attitude_ref`; the old values « icrf » and « rtn » are read as « equatorial » and « orbital »); **H3** view option « equatorial » instead of « ICRF » (pole of the central body at the top, its axes drawn; the stars stay in ICRF); **(c)** new sector frame `equatorial` (equatorial axes of the central body, requires the orbit), `inertial` remains the ICRF (right ascension, declination), like the designations `track` and `two_dir`; sky `inertial` in ICRF. A single definition of the equatorial axes for the two tools: `sim/scenario.equator_axes`, called by `radar/rf/frames.equator_axes`. Checked on the linked lunar scenario: attitude displayed 0 / 0 / 0 at t = 2 s (prograde, roll 0) and 0 / 0 / 90 at t = 100 s (prograde, roll 90) as in the editor, orbit displayed equal to that of the run in lunar equatorial axes; conversion of the angles exact to 6e-14°; sector `equatorial` equal to `inertial` around the Earth, at 23.46° around the Moon.

**Global view in the mission preparation (10 November 2026, the user's decisions)**: with a linked scenario, the view on the sphere projects everything around the ship; to see where the volumes lie in real space, a « sphere / global » toggle (« Scenario » section of the « 3D view » panel, active only with a linked scenario) replaces the sphere with the editor's view (`gui/sim_view.SimView`, the same component, **read-only**: no manoeuvre node, `read_only`) and its Info / options column beside it: central body and other bodies, orbits, trajectories, objects and data boxes, ship, global / ship / orbital views; **slider only** (no playback bar: the instant is that of the mission); Preparation tab and Results tab (at the instant of the computed mission). The volumes of the mission are also drawn in the **global view**, at full scale from the ship's apertures at t and rotated by its attitude at t (`SimView._place_volumes`), hidden sectors excluded; the « mission volumes » switch works in all the views, and the scenario editor also benefits from it for the mission that the scenario cites. The areas of responsibility of the faces are not drawn in the global view (they only make sense on the sphere).

**Two view modes in the mission preparation, options rationalised (10 November 2026, the user's decisions)**: the options overlapped (1:1 scale, axes in km, lunar background, sphere / global toggle placed among the scenario items, frame and sky without effect in the global view). From now on, at the top of the « 3D view » panel: the **mode** « sphere | global » and Show all / Hide all (common). **Sphere**: everything projected on the sphere around the ship (areas F1 to F4, volumes, ship / equatorial frame, stars, objects of the linked scenario, trajectories, names; Recenter, UI size). **Global**: full scale, the editor's view (read-only) and its own panel; **only the flight plan**: the ship of the linked scenario (its states and its attitude as flown, `scenario_link.ship_only`), without any object, or, without a scenario, the navigation of the mission (the ship on its orbit around the central body, attitude held, one period, through the editor's preview, `scenario_link.nav_run`), and the volumes at full scale from the ship; available with a linked scenario or a navigation with an orbit; Info: OWNSHIP only (no selection of the other bodies). Principle (user): the use of the radar is planned on the flight plan, not on a truth (the objects of the scenario) that cannot be known. **Removed**: 1:1 scale, axes graduated in km, lunar background and its altitude (the global mode replaces them, with the real central body).

**Mouse wheel in the mission preparation (10 November 2026, the user's request)**: when scrolling through the long columns, the wheel changed the value of the box or list under the pointer. From now on the wheel never changes a value (numeric boxes, drop-down lists, sliders): over these fields, it scrolls the page that contains them; the values are changed with the keyboard, with the arrows or with the mouse. A single filter on the application (`gui/controls.wheel_scrolls_page`, installed by `main.py`).

**Watched volumes and executed volumes (10 November 2026, the user's principle)**: the operator defines the volumes to be watched **in real space** (independent of the ship's orientation; self-defence, tied to the ship, stays in the `ship` frame); they are split into **executed volumes per face** according to the ship's coverage at the attitude of the moment (scan cones, ε window, which remains a capability of the ship); the part that no face scans is a **coverage hole**, shown as such and no longer trimmed silently. The computation already made this split per face: no result changes for the existing missions. **E1** `rect` shape (`radar/plan/optimizer.rect_mask`): centre (φ0, ε0) in the sector frame, half-width and half-height measured on the sky in the frame of the centre (X the centre, Y east, Z north), rotation about the centre (`rot_deg`); same shape wherever it is, without distortion at the pole (checked: solid angle 0.541 sr computed against 0.542 sr theoretical, 0.543 sr centred at 80° of declination); values of a new volume `[tool.mission_defaults.rect]` (centre 0 / 20°, half-apertures 30° and 15°, rotation 0, D); the cone and the box remain (the φ / ε box narrows towards the poles of its frame: for the ship frame); validation, CSV, form and « + » menu of the mission preparation (« Watched volume (rect, real space) » first). **E2** split (`radar/plan/optimizer.split_by_face`): part of the solid angle scanned by each face and coverage hole; the existing alert of the mission preparation (threshold 0.5 %, kept) now gives it: « coverage hole x % … executed: F3 y %, F4 z % ». **E3** display: on the sphere, the outline of the entire watched volume in its colour, its executed volumes in the colour of their face (Preparation tab; the Results tab keeps the colour of « Colour by »), the coverage hole in grey (opacity 0.35, D); in the global view (and in the editor), the executed volumes at full scale, one per face in its colour, and the outline of the entire watched volume at its range. **E4** Results tab: column « executed by face / hole » of the table per sector (the CSV export unchanged).

**Global view of the mission preparation, continued (10 November 2026, the user's requests)**: the Info column and the options panel of the editor are removed from the mission preparation (the view alone); the view is **always centred on OWNSHIP**, framed at each new run so that the farthest volume of the mission fits in the view (the editor's framing on OWNSHIP alone tightened it to a few tens of km), then followed (the chosen zoom kept); a sector that its frame refuses at instant t (a limb above the ship, for example) is only omitted, the others drawn (it used to remove them all); executed volumes and coverage hole drawn from the centre of the ship, like the outline of the watched volume (they were offset by the face's antenna, nearly 4 % of the radius of the sphere).

**Smooth edges of the volumes and the areas (10 November 2026, reported by the user: aliasing as soon as a volume is not in the `ship` frame)**: the masks are decided cell by cell on the (φ, ε) grid of the ship frame, at a step of 0.5°; an edge slanted with respect to this grid (a volume in a frame rotated by the attitude, the scan cones of the faces) drew steps of 0.5°. For the drawing only, signed angular margins (degrees, positive inside) are computed at the vertices of the grid (`radar/rf/geometry.sector_margin`, `face_margin`, ε window) and the surface is cut where they vanish, linearly between vertices (`build_sector_split_smooth`, `build_face_sectors_smooth`, `build_sector_volumes_km_smooth`): edges smooth to a tenth of a cell, for the watched volume, its executed volumes, its coverage hole, the areas of the faces, on the sphere and in the global view. Same areas as the grid (executed part 1.0787 against 1.0789, outline within 0.3 %); about 75 ms per volume, 0.47 s for the areas (once per ε window). The budget keeps the grid (edge error of the order of half a step).

**Range gauge (10 November 2026, the user's idea; definition (a) first, (c) afterwards)**: « range gauge » switch of the « 3D view » panel, in both modes: each watched volume filled in **green** up to the range held in each direction, in **red** where it falls short (coverage hole included), its outline kept; sphere mode: range relative to the required range (radius 1); global mode: in km. Follows the instant t (navigation of the mission). **(a) capability** (`radar/estimate/cost_estimate.held_range_ratio`): the volume alone on each face that scans it, with all the mean power of the face during its RR, shared equally between its beam positions on this face (D); in a direction, range held = R_req (energy available per position / energy needed at the local scan angle)^(1/4), capped at R_req; tables of the fast estimate (same waveforms, same scan-angle law). Geometry `radar/rf/geometry.build_range_gauge`: green part built face by face from the covered area (smooth edges), each point computed with the face of its part (at the exact edge of an area, the face it belonged to was undetermined and drew strips towards the ship); gauge surfaces without lighting (colours kept at any distance). Example: volume centred at ε = −20°, share held 100 % up to 5 000 km; at 10 000 km, from 0.77 towards 0.54 as the scan angle increases, 0 in the rear hole. **(c)** (sharing replanned between volumes at each instant): done the same day, (a) removed (see « Final allocation rule »). In the global view, the gauge is recomputed when the frame of a volume has rotated by more than 5° (rule of the volumes); in between, it rotates with it.

**Ground rule outside the exact calculation (10 November 2026, the user's question: is a volume below the ground searched?)**: the exact calculation does not search below the ground (step 3.1, P4 Q9: a direction that meets a surface at d only requires d − `surface_guard_km` = 10 km, at least the resolution; ≤ 0: no volume); the fast estimate, the gauge and the full-scale drawing ignored it. From now on: `cost_estimate.useful_range_km` (same rule, surfaces of the mission's sky in the ship frame, `environment.surfaces`); `estimate_sector_faces(..., sky)` costs these directions at d − guard (E ∝ R⁴) and ignores those without a volume; the gauge compares the range held with the useful range (red only below it; sphere: relative to the useful range); in the global view, hulls of the executed volumes and outline at the useful range (they follow the ground). Example (demonstration): S01 (8 000 km) pointed 97 % towards the Earth at t = 2 100 s, estimated cost 130 % → almost zero.

**Playback bar and live load per face in the mission preparation (10 November 2026, the user's requests)**: below the view (both modes), with a linked scenario: |<, play / pause, >|, speeds x1 to x1000, slider over the duration of the run, instant and date; playback **only moves the display** (volumes recomputed with the ship's navigation at the displayed instant, objects, global view, gauge), the mission stays unchanged; « Use this instant » carries the displayed instant over into the mission (its navigation and its sky). « Live load » bar: load of each face at the displayed instant (`cost_estimate.face_loads`, fast estimate with the ground rule): energy (share of the face's mean power) and emission time (lower bound), in green below the mission's load ceiling, orange above, red beyond 100 %; also follows the instant of the mission. A displayed instant costs about 0.4 s (volumes 0.23 s, load 0.09 s): about 2 to 3 frames per second in playback. This first bar (one bar per face, reference 2 MW, without reallocation) is replaced the same day by that of the final allocation rule (below).

**Final resource allocation rule, passes R1 and R2 (10 November 2026, task entrusted by the user)**: « the radar manages its resources by itself, to match what is asked as closely as possible, without under-use ». At a given instant, the rule shares the resources among all the needs of the mission; it will replace everywhere the sharing in proportion to the needs (§7.15 point 4): fast estimate (R2, done), exact calculation (R3), later the flight (6.5). Defects of the old rule: the range was never a lever (only the RR degraded), the faces were fixed by the ±45° areas, time and energy were not arbitrated together, the surplus went in proportion to the needs (under-use as soon as one face fell short while the pool had margin).
- **The user's decisions**: **A1** in a tier that falls short, the range degrades first, down to the floor ρ_min, then the revisit; **A2** ρ_min = 0.8 (`tool.global_opt.rho_min`); **A3** uniform degradation over all the directions of a volume (max-min); **A4** ρ common to all the volumes of a tier; **B1** a direction may move to the neighbouring face only in the overlap of the 75° cones; **B2** without a threshold: at the lowest cost; **C1** resources of the rule: energy (pool of 8 MW, supply of each face, operator's ceiling `face_elec_mw`), S time and Ku time of each face; heat, computation, memory and beams remain checks of the verdict; energy and time of a part proportional to its level; **C2** `load_ceiling` (0.8) hard constraint, on all these resources; **D1** the surplus shortens the revisits (rates) down to their floor, common factor; **D2** `realloc_mode` keeps the order of the tiers and designates who receives the surplus (`NONE`: left free, `PRIO_SEARCH`: search revisits down to `rr_min_s`, 1 s by default, `PRIO_TRACK`: tracking rates, not modelled by the fast estimate); **E1** each instant independent in preparation (the continuity between instants belongs to the flight). Margin (the user's question: avoid a tightest-possible setting being refused by the exact calculation): **no margin stacked** on `load_ceiling` (that would be under-use); **M1** the fast estimate will be recalibrated by the exact calculation (ratio exact time / lower bound per face and per volume), « not recalibrated » displayed before; **M2** « at the limit » alert when ρ < 1 or a load is at the ceiling; **M3** recalibration kept as long as the geometry and the requirements of the volume do not change. Known gap of the fast estimate: energy −1 % / +4 % of the optimizer, time only as a lower bound (up to ×27 per cell): this is what the recalibration corrects. **Correction of 10 November 2026 (R3, measurement of the recalibration)**: the energy gap of −1 % / +4 % does not hold in general. On `mission_example`, S01 (5 000 km, 1 000 m², 5 000 m/s, RR 20 s), the table asked for 8 385 J per position at broadside, the optimizer's laws 68 J, the optimizer itself 113 J per position at the mesh it chooses (2 HPBW, 478 positions instead of 996): about ×150 over the entire volume. Causes: (1) the table is built on single-look detection (Pd at each look, `rm.solve` without a cumulative criterion), whereas the optimizer judges the cumulative criterion of the volume over the approach (v × RR): ×14 on this cell; (2) the table stays at the default Pfa and the default mesh, whereas the optimizer chooses the Pfa by its false-alarm budget and the spacing of the positions per volume. Remedy (the user's choice, option (c)): a **cost profile per volume** (`radar/estimate/cost_profile.py`), see the entry « Cost profile per volume ».
- **R1, the rule** (`radar/plan/allocation.solve`, pure function): a need (`Demand`) is cut into parts, each with its cost at full service on each face that can serve it (energy drawn from the bus, S time, Ku time; NaN elsewhere); resources (`Budgets`): pool, limit of each face, time, load ceiling. Tiers served in order; within a tier, **progressive filling**: a common service level m as long as the needs compete for a resource, a need only rising higher with what the others cannot use (no under-use); then the surplus to the revisits (h up to `h_max`); finally the parts served at the **lowest physical cost** (energy relative to the pool, time relative to the available time, the same reference for all the faces: a normalisation by the ceiling of each face made a capped face look expensive and sent everything to the neighbour at double cost, corrected). Effect of a level m on a search: ρ = m^¼ down to ρ_min, then RR × ρ_min⁴ / m; above 1, RR / m; on a tracking: m × tracks; P0 to P2 not served in full: mission not tenable. Each step is a linear program (y_rk part of row r served by face k, weighted by the level; Σ_k y_rk = m; Σ y_rk c_rkj ≤ ceiling_kj); the parts of a single face are summed exactly, the overlap parts grouped when their cost ratios between faces agree within `tool.global_opt.alloc_ratio_bin_db` = 0.5 dB (D, numerical setting); a quick test avoids the blocking program when each part has a free face. Output: per need, level, ρ, RR held, tenable tracks, sharing between faces, transferred part (a cost tie is not a transfer); per face and for the ship, the loads, the limiting resources, the alerts, the state OK / DEGRADED / NOT_TENABLE. The old `allocate()` remains that of the exact calculation until R3.
- **Solver**: HiGHS called directly (`highspy` if it is installed, otherwise the copy that scipy embeds, same API; `linprog` as a last resort). Reason: `scipy.optimize.linprog` 1.15 reads the whole basis back from C++ once per column after the solve (quadratic): 15 s for 0.2 s of solving at 7 800 columns (the user's decision, no new dependency).
- **R2, fast estimate** (`radar/estimate/cost_estimate.allocation_demands`, `live_allocation`): needs of the rule at the instant: always-on load of each face (tier 0); each volume cut into cells of the grid, each costed on every face whose 75° cone contains it, at its own scan angle, ground rule included; energy / `CHAIN_EFF`, S time as a lower bound (energy × PAE / peak power); tracks on their face (energy, Ku time); coverage hole left to the gauge. A single computation per set of volumes, instant and settings (cache) for the bar and the two views; **0.22 s per instant** on the demonstration (1.2 s at the first call, loading of the solver). The volumes hidden on the display remain counted (the radar executes them; D). `held_range_ratio` (gauge (a)) and `face_loads` removed.
- **« Live load » bar** (the user's choice): one column per face, one bar per resource (E, S, Ku). E: 100 % = the reference of the face (`power.face_elec_mw`, 2 MW = pool / 4); beyond it, power taken from the share of the other faces: red bar, the part beyond 100 % redrawn over it in a second, darker red. **Hatching**: on the three bars of the face that serves them, the parts transferred from a neighbouring face (overlap); on the E bar of a lending face, the power lent (between its use and 100 %, in proportion to the margins of the lending faces). S and Ku: share of the time, load ceiling dotted; orange at the ceiling. Tooltips: MW drawn, lent or borrowed, transfers, ρ and RR of the volumes served by the face; on the right, the state of the allocation and its alerts. The mission passes its settings to the view (`set_mission_global`).
- **Gauge (c)** (`radar/rf/geometry.held_ratio_function`, both modes): each volume filled in green up to the ρ of the rule (uniform, A3), red in the coverage hole, capped by the useful range (ground).
- **Demonstration** (`gauge_demo_mission.json`, t = 590 s): F3 draws 142 % of its reference by borrowing from the pool, everything is held (OK, no limiting resource): this answers the user's question about the face « at 145 % ». To see the degradation, cap the faces (`face_elec_mw`).
- Tests (with the user's agreement): 5 tests of the rule and one R2 test (`test_rule_*`, `test_live_allocation_from_the_fast_estimate`) with the old allocation test and that of the fast estimate: 8 passed; the user's trial in the mission preparation: OK. Model version unchanged (the exact calculation only changes at R3).
- **Remaining (as of 10 November 2026, afternoon)**: **R3** the rule in the exact optimizer (5.2) in place of the proportional sharing, exact times of the optimizer, confirmation by recomputation at ρ·R (bisection if non-linear, like `radar/plan/margin.py`), recalibration of the fast estimate (M1 to M3), before / after comparison on the N3 cases, model version; **R4** final documentation. **R3 and R4 done the same evening: following entries.**

**Final allocation rule in the exact calculation, pass R3 (10 November 2026, model V6.37.0)**: `optimizer.run` now shares out the ship's resources by the final rule (`allocation.solve`) in place of the proportional sharing (`allocate()`, removed).
- **The user's decisions for R3** (recommendations accepted, question by question): **1** cost of a part on the neighbouring face: first the ratio of the fast estimate, revised the same day for `face_overlap` (exact cost with the plan kept, already computed by the optimizer, step 5.3 P3); **1 bis** a transferred part is carried **with the plan kept** (no exact replanning of the transferred directions: that belongs to the flight, 6.5); **2** the surplus stays with the margin reuse (`radar/plan/margin.py`, PRIO_SEARCH / PRIO_TRACK), the rule serves the shortfall; **3** recalibration stored in a separate cache, not in the mission file; **4** one ratio per face and per volume (M1); **5** threshold of the M2 alert: 0.005 below the ceiling; **6** verdict of a volume held at ρ_min ≤ ρ < 1 with its revisit: **DEGRADED**; revisit given up, or tier P0 to P2 not served in full: NOK; **7** tolerance of 0.005 on the level; **8** no time ceiling, the economical confirmation (below). Energy line of a face in the verdict (question asked during R3a): **need at full service / its own limit** (supply of 8 MW or operator's ceiling `face_elec_mw`); the ship's line: total need / pool of 8 MW.
- **R3a** (`allocation.items`, `exact_demands`, `allocate_rule`): the exact needs (energy drawn from the bus, real S time of the optimizer and no longer the lower bound, Ku time, calibration in the always-on load) become the needs of the rule; the report keeps the keys that the verdict, `margin` and the printout read (`faces`, `partial`, `tiers`, `flags`), the full report of the rule under `rule`. A face is said to be capped when the operator gives it a ceiling below the pool (`capped`).
- **R3b** (`allocation._search_rows`): the part of a face's load that a neighbour reaches within its scan limit (`face_overlap`, pairs k > j) becomes a part served by one or the other, at its cost on each; a direction that two neighbours reach is in two pairs: the pairs of a face are reduced so as never to exceed its load.
- **R3c, transfers** (`allocation.moved_results`, `optimizer._assemble`): a first assembly, then, if the rule has transferred parts, the per-face totals of the sectors concerned are shifted (energy and S time according to the sharing served; positions, energy per refresh, dissipation and mean power in proportion to the energy lost or gained; maximum scan angle of a new face = the scan limit) and a second assembly redoes tracking, computation, scheduler and heat. A shifted sector (`_moved`) no longer offers a transfer: no back-and-forth. The transfers are under `power_allocation["moves"]`.
- **R3c, confirmation at ρ·R** (`optimizer._confirm`, after the global fixed point, before `margin`): a volume that the rule does not serve in full is truly replanned at ρ × R and at its held revisit; the rule reads its level again on this plan; for a volume already replanned, a probe (`h_max`) lets it rise above 1 up to the requested plan, to find out whether it was reduced too much. Correction ρ ← ρ · m^(1/n) with n = 4 at the first step, then **the secant of the volume's last two plans** (the real cost varies more slowly than R⁴: fixed cost per position, false alarms; n ≈ 3.2 measured); once the range is at ρ_min, the revisit gives way (cost in 1/RR). Target aimed 0.25 % too low (convergence from below the ceiling); accepted when the probed level is within [1; 1.005]. At most **`tool.global_opt.confirm_replans` = 4** replannings (D; 3 at the start, raised to 4 the same day: a volume spread over four faces by the transfers needed one more); beyond that, the last plan is kept and an alert says so. A volume that recovers its demand goes back to its first plan. The result of a replanned volume keeps the demand (`_range_asked_km`, `_rr_asked_s`) and what it was planned for (`_rho`, `_rr_tenable_s`); `partial` gives the total degradation with respect to the demand.
- **R3d, verdict** (`radar/plan/validation.py`): new state **DEGRADED** (between ALERT and NOK; mission state NOK > DEGRADED > ALERT > OK, `validation.overall`); **« at the limit »** list (M2, `verdict["tight"]`): resources within 0.005 below the ceiling and volumes at ρ < 1; Results tab: « degraded » count, colour **#c8551e** (proposed during the implementation, validated by the user on 10 November 2026), rows sorted NOK, DEGRADED, then the rest.
- **R3d, recalibration** (`radar/estimate/calibration.py`, M1 and M3): after an exact run of the mission preparation (never by the tests), ratio exact / estimate per volume and per face, in energy and in S time, on the volume's own plan (before transfers); a replanned volume is compared with the estimate of its reduced demand. Cache `cache/radar/estimate/calibration_cache.json` (outside the repository, `.git/info/exclude`, 512 volumes at most), indexed by the fingerprint of the volume as the operator defines it (its frame, its geometry, its requirements; not its name or its display), of the parameter file and of the model version (M3 automatic; the attitude does not count). The « Live load » bar and the gauge apply it, labelled « Live load (not recalibrated): » as long as a volume does not have one. The same cache keeps, for the set of volumes of a mission, the always-on load of each face measured by the exact calculation (entry « Cost profile per volume »).
- **Mechanism trial** (copy of `mission_example` capped at 0.1 MW per face, test values, not performance): transfers F1 → F4 for S01 and redistribution of S03 over the four faces; confirmation ρ 0.858 → 0.828 → 0.827; verdict DEGRADED (3 volumes at ρ ≈ 0.83, revisits held, 0 NOK). Duration of a run: 1 min 34 without degradation, 2 min 46 with 3 replannings.
- **R3e**: 6 targeted tests (rule on an exact result, transfers, DEGRADED and M2, fingerprints, always-on load of the fast estimate); model V6.37.0; before / after on the N3 cases (impact report, `tests/snapshots/JOURNAL.md`).

**Cost profile per volume for the fast estimate (10 November 2026, the user's option (c))** (`radar/estimate/cost_profile.py`): the measurement of the recalibration showed that the table of the fast estimate overestimated by about ×150 on `mission_example` (see the correction in the R1 / R2 entry: single-look detection against cumulative criterion, default Pfa and mesh). From now on each volume is costed by **its profile**: energy of one position at each scan angle of the table (0 to 75°), at the frequency of the table, with the optimizer's laws (candidate waveforms of the sector, Pfa from its false-alarm budget for its positions by powers of 2, cumulative criterion, reception setting, velocity range), the cheapest one that reaches the range, pulse shortened; otherwise the longest range at full pulse. The sky noise per direction is left aside (like the table), the mesh is left to the recalibration.
- Computed once per volume (3 to 5 s), in the **background** (a process), cached in memory and on disk (`cache/radar/estimate/profile_cache.json`, outside the repository) under a fingerprint of the volume's **requirements** (not of its geometry: rotating or moving a volume, changing the instant do not recompute it), of its positions by powers of 2, of the parameter file and of the model version. During the computation, the table serves as a fallback and the bar displays « Live load (estimating...): »; the view is redrawn when the profile is ready.
- Check: ratios exact / estimate on `mission_example` 0.79 / 1.04 / 0.97 (energy and S time), against 0.006 to 0.05 with the table; S01: 4.6 kW estimated for 3.6 kW exact (574 kW with the table).
- **Always-on load of a face** (the user's question: where do 40 kW of difference come from?): the fast estimate counted the processing at its ceiling `power.dbf_kw` (50 kW), the exact calculation the consumption computed at step 4.4 (static part 20 % = 10 kW, plus the load): 113.1 kW against 70.8 kW seen from the bus. The user's choice (c): the static part before any exact run (`cost_estimate.always_on_static_w`, 70.75 kW), then the always-on load measured by the exact calculation for this set of volumes (`calibration.always_on`). Description of `power.dbf_kw` corrected.
- Option `profiles` of `allocation_demands` / `live_allocation`: `None` (table only: the tests), `"background"` (the interface), `"wait"` (the recalibration, measured against what the bar displays).

**Pass on the geometry and the playback (10 November 2026, the user's request, screenshot: volumes low on the horizon that cross the ground, fans of green strips)**
- **G1, no rebuild** (`ui/suite/sim_view.py`): `VOL_REBUILD_DEG` 5° → **0.5°** (the user's value), applied to the rotation of a volume's frame and, new, to the **central body seen from the ship** (direction of its centre in the ship frame and apparent radius, `_ground_view`, `_ground_moved`): the ship's movement along its orbit triggered no rebuild, although the cut by the ground depends on it.
- **G2, exact cut at the horizon** (`radar/rf/geometry.limb_function`, `split_at_limb`): each vertex was placed at the useful range of its direction; at the horizon this range jumps (grazing, the ray touches the ground at the horizon distance, just above it goes to the full range), hence the triangles joining a point on the ground to a distant point. The surfaces (executed volumes, green and red gauge) are cut along the horizon (zero angular margin); the ground part is refined to **0.25°** in a band of **3°** below the horizon (proposed during the implementation, validated by the user); between the ground part and the sky part, a wall follows the **tangent cone** from the horizon distance to the full range; the walls towards the radar no longer start from the horizon edge.
- **G3, outline** (`place_outline`): densified to **0.1°** (validated by the user), with a sharp step at the crossing of the horizon (ground side at the horizon distance, sky side at its range).
- Check without a window (volume of 3 000 km, Earth seen from 400 km, horizon at ε −19.8°, 2 293 km): triangles straddling the horizon 360 → 0; outline segments jumping the horizon 2 → 0; gauge 0; no vertex below the ground; construction 0.15 s (volume), 0.12 s (gauge). The user's opinion on screen: "clearly better (not perfect)".
- **Playback** (the user's finding: fast forward "incredibly slow", CPU at 100 %, displayed FPS good): a displayed instant cost about 3.2 s (profile). Corrections: the global view received the mission at every instant, which forced the rebuild of all the volumes (`set_mission` only when the mission changes); the sphere, hidden in global mode, was recomputed (it is recomputed on returning to sphere mode); the slider processed each intermediate position (only the last one is processed). Then, at the user's request, **lightened playback** (`ui/suite/scene_view.py`): while the slider is dragged, and during playback between two full rebuilds, only the ship, the objects and the instant follow, and the volumes already built rotate with their frame (`SimView.defer_rebuild`); everything is rebuilt on release, on pause, and at most every **`PLAY_HEAVY_S` = 2 s** during playback (validated by the user). Costs: 0.10 s per instant in lightened playback, 1.2 s for a full rebuild. The user's opinion: suitable.
- **Orphan processes**: 25 computation processes (`multiprocessing` pools) remained after the tools were closed or scripts were stopped, idle but keeping their memory. The initialisation of the computation processes (`optimizer._mark_pool_worker`, also for the pool of the profiles) now watches the parent process and stops the computation process as soon as the parent has disappeared (checked by a simulated abrupt stop).
- Spotted in passing, without change: the redundancy check of the mission preparation (`radar/plan/redundancy`, in a thread) runs for a few tens of seconds after each loading or modification and slows down the display during that time.

**Stale numba cache after a pull (found on 10 November 2026)**: `python -m sim.run` crashed (access violation in `propagate._rk4_compiled`) on this machine after the pull of P1 to P3: numba does not invalidate its cache (`__pycache__/*.nbi`, `*.nbc`) when a compiled function of another module called by the cached function has changed. Fix: cache set aside, recompiled at the first run (about 10 s more). To do after a pull that touches `truth/fast.py`, `sim/fast_preview.py` or `truth/propagate.py`: delete the `*.nbi` / `*.nbc` files from the application's `__pycache__` folders. The editor's "Record run..." was affected in the same way.

**Width of the columns of the Mission Scenario Editor, 1 November 2026** (the user's request): P69, when a file is opened, the options column takes the width at which each field, the lines of the tree and the columns of the Actions table are displayed in full, and the Info column the width of its longest lines; the 3D view takes the rest. A wider form chosen afterwards widens the column at the expense of the view (at least 400 px for the view); otherwise the width set by hand is kept. The width wish of a numeric field follows the font (11 digits) instead of a fixed 110 px.

**V1 folder removed, 1 November 2026** (the user's request): P76, the root of the repository directly holds `app/` and the two `.exe` launchers, which still look for `app/` next to them; P68 remains valid with this root in place of `V1/`.

**Numba kernels, 1 November 2026** (the user's request): P75, the attitude step of all the objects of a run (`sim/attitude.Fleet`, `sim/fast.fleet_step`) and the multitrack grouping (`sim/fast.multitrack_labels`) are compiled. Without Numba, the old code runs. Trajectories, attitudes and events are identical to the old code on the three scenarios and on a scenario covering all the attitude types (zero deviation); the multitrack groups are identical over 300 random draws.

**Rate of the 3D views, 1 November 2026** (the user's request): P74, the limit came from Python, not from the graphics card nor from the antialiasing (no measured effect). An orbit of a celestial body is sent again only if it moves by at least 0.25 pixel; the points and matrices are written directly into VTK; the ephemerides of the 50 bodies are computed every 30 s of the run and interpolated by a parabola between these nodes (maximum measured deviation of 3 m, Metis); in the ship view, the rotation of a moon is recomputed only if it exceeds one pixel; the clipping planes are recomputed every 15 frames when the camera does not move. On `TEST_MOON_INTERCEPTION.json` at 1900 x 957: global view from 29 to about 55 fps, ship view from 38 to about 54 fps.

**Equatorial reference frame of the central body, 1 November 2026** (the user's request): P73, the orbits of a scenario (elements and state) and their display are given in the axes of the equator of the central body (`scn.equator_axes`), and no longer in ICRF: Z is the pole around which the body rotates in the direct sense (IAU pole reversed for a retrograde rotation, Venus and Uranus), so that an inclination below 90° is an orbit in the direction of the rotation; X is the ascending node of the body's equator on the ICRF equator. For the Earth, these axes are those of the ICRF, so nothing changes. The Info box gives position, velocity and orbital elements in these axes; equatorial nodes and inclination too. The files `TEST_MOON_INTERCEPTION.json`, `TEST_MAX_LOAD.json` and `jupiter_opposition_mass_engagment.json` were converted to keep exactly the same trajectories; their values therefore change. The "inertial" frames of the manoeuvres, of the fixed attitudes and of the relative states are also these axes (displayed "body equator axes", the file key remains `inertial`); the inertial thrusts of the files were converted. The direction of the nose in Info is in these axes; in the global view, "Recenter view" and the mouse rotation take this same pole as the vertical. What remains in ICRF: the internal calculations, the navigation message and the mission preparation tool (navigation, volumes in RA / Dec).

**Data boxes without overlap, 1 November 2026** (the user's request): P72, at each frame and at each camera movement, each box takes the first free place among eight around its symbol, on three rings, without covering another box, a symbol, the manoeuvre node or the text of an event. It returns to the right of the symbol as soon as the place is free and otherwise keeps its place, to avoid jumps. Beyond the first ring, a line connects it to its symbol. Beyond 200 boxes, each one stays to the right of its symbol. The size of the boxes is estimated from the number of characters.

**Explicit labels, 1 November 2026** (the user's request): P71, no more abbreviations on screen: data boxes, Info, manoeuvre node, forms, actions and facts of the celestial bodies are in full English (`closest approach`, `Ascending node`, `speed change`, `radar cross section`...). Only the display changes; the keys of the scenario files (`pnr`, `rtn`, `raan_deg`...) remain. Elements and Actions are framed like Info.

**Target and rendezvous preparation, 1 November 2026** (the user's request): P70, with an object selected, a right click without dragging on another unit opens a "Define as target" menu. Only one pair at a time: a new target replaces the old one; the target remains a state of the view, neither saved nor used by the simulation. A multitarget has as its trajectory the mean of its members, that of the planned path. Four bars surround the target's symbol, in the colour of its identity. `truth/encounter.py` computes, on the planned trajectory of the selected object, the next ascending node and the next descending node relative to the target's plane taken at the same instant (triangles, in the colour of the selected object, value: angle between the two planes), and relative to the equator of the central body (kites, same colour, value: inclination). The closest point of passage is that of the two objects at the same instant, marked with a cross on both trajectories, with the separation, the time before passage and the relative velocity. Everything is recomputed at each change of the manoeuvre node, from its real-time preview (without PN or Singer); nothing is marked on OWNSHIP's trajectory in the ship and orbital views, where it is not drawn. The Info box gives the inclination of the orbit on the equator of the central body.

**Refreeze V6.36.0 and symbology, 8 November 2026** (the user's request): the snapshots of the rotation around the centre of gravity (P67) had not been refrozen in the repository; refreeze on `d36eeae` (8 574 values, same changes as the N3 of 30 October, see `tests/snapshots/JOURNAL.md`), four tests corrected (the code was right). Mass of Nereid: GM = 1.7 km³/s² (the user's estimate, no measured mass: radius 170 km, density 1.0 to 1.5 g/cm³). Symbology: colours in `[tool.display.identity_colors]`, see P11 / P25 above. N3: 86.2 min, 320 passed, 14 failures before the refreeze (the 10 snapshots and these 4 tests).

**Camera kept and real-time values of the node, 8 November 2026** (the user's requests): P77, the view sometimes zoomed out during the editing of a manoeuvre: each automatic propagation (node released, form) rebuilt the scene and put the camera back to its default place. The camera (position, focal point, vertical, angle, pivot) is now kept when the run shown is that of the same scenario; it is reframed only when a file is opened or created, when a log is opened, at the first run and when the central body changes (`SimView.show_run`, `_rebuild(keep_camera)`). P78, the Info and the data boxes follow the node while it is being dragged, without waiting for the full propagation: as long as the run shown lags behind the changes of the manoeuvres (`NodeTool.edits`, counted by the node and by the editor's box, compared with that of the launched run), the node's body takes its real-time preview (`_live_track`): state at t if it is after the start of the preview, and closest point to OWNSHIP (instant, distance, reached or not) recomputed at each step (`_cpa_now`, same straight-line refinement around the closest record as `_cpa_all`); for a manoeuvre of OWNSHIP, that of each object. The full run replaces these values as soon as it has taken the last change into account. Measured off screen: 23 ms per editing step (lunar scenario), 59 ms for a manoeuvre of OWNSHIP with 310 bodies (Jupiter).

**Copy RADARv6_RS: real-time architecture, 8 November 2026** (the user's request; decisions A1 to D2 in `Working_notes/live-architecture.md`): the simulator moves to a live simulation, without a precomputed propagation between two modifications. Steps L1 to L7: step-by-step engine, checkpoints every 10 simulated s, instant touched by a modification, computation front in the background up to the end date, 3D view on the engine (clock bounded by the front, projections refreshed 2 times per second), log drawn from the history, clean-up. **L1 (8 November 2026)**: `sim/propagate.LiveSim` carries the state of the whole fleet (states, appearances, impacts, PN, Singer and its generators, attitudes, recording); `step()` advances by one step (`meta.step_s`, cut at the events), `advance_to(t)` up to t, `truth()` returns the recording made so far; stop at the end date or at the ship's impact. Same calculation as the former single-piece function, in the same order; `propagate()` is LiveSim run to the end. Safeguard: the three scenarios (Moon 37 bodies, Jupiter 310, TEST_MAX_LOAD 1 011) give the 42 arrays of `Truth` bit-identical to those of RADARv6; `tests/test_sim.py`: 61 passed, `test_window_closes_during_the_playback` failed once through a crash of its test process (passes alone three times, as in RADARv6). **L2 (8 November 2026)**: checkpoints every `sim.checkpoint_s` = 10 simulated s (the user's decision), the first one at t = 0 (`LiveSim.checkpoint`, `checkpoint_before`, `restore`). A checkpoint keeps the state that evolves: states, active and appeared bodies, instants of appearance and impact, PN (in progress, finished, start, passing distance), Singer acceleration and the exact state of its generators, attitudes (current waypoint, events; arrays of the compiled fleet or each body's own state), clock and length of the recording. The position in the events, the bodies still to appear and the arrays of the current waypoint are taken again from the scenario on resuming (a modified scenario too, L3). `restore(ck, source)` also takes over the recording and the checkpoints of another run up to ck (the past before a modification stays right). Safeguard: on the three scenarios, resumptions at four instants in the same engine and at mid-course in a new engine, run to the end: bit-identical to the single-piece run, with and without the compiled kernels (Moon); cost of the checkpoints not measurable over the duration of a run. **L3 (8 November 2026)**: `sim/live.first_change(ancien, nouveau)` gives the first instant at which an input of the propagation differs (None: name, identity, jammer, RCS deviation, mission file, navigation settings, order of the bodies; 0 in case of doubt: central body, epoch, step, seed, unknown key, ship's orbit, absolute state); duration: the shorter of the two; manoeuvre added or removed: its instant (PN triggered by the distance: 0, the user's decision); Singer added or removed: 0 (its draws run from t = 0); attitude waypoint: the instant of the first one that differs; object or group added, removed or modified: its entry (0 for an absolute state, otherwise its appearance). `sim/live.resume(moteur, scénario)` resumes from the last checkpoint strictly before this instant (a checkpoint taken at the instant itself has already applied its events), the earlier recording kept; an order of the bodies changed without physical effect resumes the present state in the new order. The draws of Singer and of the group members are seeded by the body's name (`[graine, 0 ou 1, crc32(nom)]`, the user's decision: an addition or a removal no longer changes the draws of the others; the results are no longer identical to those of RADARv6 for the bodies concerned); the checkpoints are indexed by name. Safeguard: 14 modifications of the lunar scenario (impulse, thrust, waypoint, object added, size and appearance of a group, duration lengthened and shortened, identity, start of the PN, reordering of the objects and groups, ship's orbit): expected instant and resumed run bit-identical to the full run of the modified scenario; L2 redone, identical. **L4 (8 November 2026)**: `sim/live.Front`, the computation front: a background thread drives the run towards its end date and stops there (`front.t`: where it has got to); `front.edit(sc)` deposits the modified scenario, taken at the next step by `resume` then put in place all at once (`front.generation` + 1), the old run abandoned as it is, never mixed with the new one; of several modifications that arrived in the meantime, the last one counts; a reader takes `front.sim`, a whole run at any instant, and reads it while it grows. Safeguard (lunar scenario): front run to the end, read 206 times during the calculation, identical to the full run (2.3 s, without slowdown); 12 modifications in bursts during the calculation: at the end, identical to the full run of the last scenario; modification after the end: resumption, identical; change of identity: run kept; clean stop. `tests/test_sim.py`: 66 passed after L1 to L3. **L5 (8 November 2026)**: the 3D view on the front. Geometry (L5a): computed by the front in chunks of 10 records (`sim/geometry.GeoBuffer`, arrays allocated for the whole run, read without copy), an instant computed once two records behind it (`live.GEO_LAG`: the ship's angular velocity at i reads its attitude at i + 1, interpolated between i + 1 and i + 2), the last ones at the end: bit-identical to `geometry()` on the whole run; after a modification, kept before the touched instant when the bodies are the same (a changed RCS deviation: recomputed). Draws of the RCS deviation and of the tumble axis seeded by the name (the user's decision). The view reads the front `tool.display.sim_front_refresh_hz` = 2 times per second (decision B4): the same run that grows is only completed (10 to 30 ms), a new run (a modification) replaces the displayed one once computed beyond the clock (L5b a: until then the old one stays displayed, the status says "computing the edit again"), without rebuilding the scene when the bodies and the central body are the same (0.4 to 0.5 s otherwise); a modification without physical effect (classification, names) updates the view at once, as before. The clock waits at the end of the computed run, the slider stays at the scale of the end date (L5c); no more Propagate button, 1 s wait or automatic propagation threshold, a progress bar of the front (L5d). Manoeuvre node: during a drag, the editor's scenario is sent to the front at most 2 times per second, the preview of the body alone remaining immediate. Caches of the orbits and of the places of the celestial bodies indexed by the epoch and the central body, and no longer by the run object (which the front replaces at each growth: 1.1 s per frame otherwise). Safeguards: geometry by chunks identical (Moon with and without modifications, TEST_MAX_LOAD); off-screen view (Moon): first run displayed at 6.2 s (of which 3.9 s of scene construction, as before), modification behind the clock (old run kept then new one, identical to the full run), clock never beyond the computed run at x1000, at most 2 sends per second during a drag; `tests/test_sim.py`: 66 passed after adapting 4 tests to the old flow (worker, load_timer, debounce, Propagate). Known regression: renaming an object restarts the calculation from its entry (0 for an absolute state), the view being renamed at once.

**Correction of 10 November 2026 (real state of the merged code, confirmed by the user)**: the design changed at the end of the day on 8 November; the merged application (`aa86f67`) has **no** computation front. The editor shows an **approximate preview** recomputed at each modification, node drag included (`sim/preview.py`, compiled in `sim/fast_preview.py`: same forces as `sim/propagate`, two-step RK4, 15 s for the free objects and finer for the thrusts, the PN and the approaches; without Singer; other bodies above `TIDE_MIN_KM` only), then "Record run..." launches the **real calculation** (`python -m sim.run`, full model, separate process, `.npz` log next to the scenario). What exists: L1 (`LiveSim`, used by `propagate()` and therefore by `sim.run`), L2 (checkpoints, `sim.checkpoint_s`), L3 (`sim/live.first_change`, `resume`, `affected_rows`); L2 and L3 serve only the tests. Never committed: L4 (`sim/live.Front`), L5 (view driven by the front, `tool.display.sim_front_refresh_hz`, clock bounded by the front). L6, L7 and decision B no longer arise as such. The unused L2 and L3 code is kept for now (the user, 10 November 2026: useful later if the radar runs in a live simulator, D1). Detail: `Working_notes/live-architecture.md`.

**Overlapping data boxes: multitargets, 8 November 2026** (the user's request, fork RADARv6_RS): the boxes of close RVs piled up, unreadable (close-up ship view, groups a few thousand km away). Two causes: the "zoomed view" threshold (`sim_multitrack_off_km`) was judged at the focal point, the ship, and the distant RVs were never grouped; the grouping looked only at the symbols (30 px), not at the boxes (≈ 235 × 126 px in full). From now on, two objects of the same identity and the same class form a multitarget if their symbols are less than `sim_multitrack_px` apart (the zoom threshold judged at the depth of each one) or if their boxes would overlap at their usual place, whatever the zoom; zoomed on a group, its members spread apart on screen and the multitarget comes undone (`_multitracks`, `_mt_box_px`, `fast.multitrack_labels`). Boxes of different identities remain separated by the placement around the symbol. Measurement (lunar scenario, ship view, camera far then at 150 m from the ship, t = 330 to 1 500 s): no overlapping pair of boxes. `test_multitracks` adapted.

**Smooth drag of the manoeuvre node, 8 November 2026** (the user's request, fork RADARv6_RS: the node lagged behind the mouse): each movement recomputed and redrew the whole preview, 415 ms per event (lunar scenario). Corrected: grid of the other bodies of the views kept per central body and epoch (`prop.view_third_bodies`; 250 ms, rebuilt at each run); shadow of the ship kept as long as its trajectory is the same, and its marks deferred to the release (46 ms); preview of the node kept during the drag; free fall of the node's trajectory compiled (`fast.coast_path`, identical to within 5·10⁻¹⁰ m, 21 → 3.5 ms); kernels compiled without the Python lock (`nogil`); during a drag, the preview of the whole fleet computed in a thread (`_PreviewWorker`, the last request wins, a result older than the one displayed never shown) and redrawn at most `DRAG_FLEET_HZ` = 10 times per second. Measurement (one event every 16 ms for 3 s): lunar scenario, node alone 19 ms per event; with the fleet, median 25 ms, the fleet following ≈ 9 times per second; Jupiter, median 43 ms, of which 21 ms of graphics rendering (not touched, the user's decision of 1 November). `tests/test_sim.py`: 67 passed.

**Manoeuvre node always in front, handles harmonised, 8 November 2026** (the user's request, fork RADARv6_RS): zoomed out, the radial − handle disappeared into the Moon (3D objects of the scene rendering, hidden by the bodies). The drawing of the node (ring, spokes, icons) moves into a rendering layer above the scene, which shares its camera and whose depth is cleared (`SimView._front_renderer`, `front` option of `_poly`, emptied at each rebuild): nothing hides it any more; the planned trajectory stays in the scene (hidden behind a body, as it should be). The handles, previously a shaded sphere (+) and a circle (−), are flat icons turned towards the screen, inspired by the KSP node and identical for + and −: one shape per axis (prograde circle, normal triangle, radial square), their + or − sign in the centre, without a text label (the user's request: "prograde", "normal +"… removed) (`_icon`); axis colours and depth cue (handle turned towards the back: 70 % of the size, 55 % of the colour) unchanged. Checked on a capture (lunar scenario, global view zoomed out, Moon behind the node). `tests/test_sim.py`: 67 passed.

**Grouped event labels, 8 November 2026** (the user's request, fork RADARv6_RS): in the global view, the marks of a group ("RV_OS#0 appears"… fifteen times) piled up into an unreadable blot. Same logic as the multitargets (`_marker_groups`): first, the events of the same body at the same place form one label ("RV_OS#0 appears, PN"); then the labels of the same type whose points are less than `MARK_GROUP_PX` = 8 px apart or whose texts would overlap on screen make only one, with their number: "15 x RV_OS appears, PN", or "35 x appears, PN (RV, RV_OS)" for several groups. Each event keeps its point; the label is at the place of the first one; the grouping is redone at each camera movement. Measurement (lunar scenario, t = 290 s, 70 events): 1 label in the overall view, 2 at 300 km from the ship, each RV_OS alone up close except those whose texts would overlap. `tests/test_sim.py`: 67 passed.

**5. Next, in order** (update late in the evening: (1) to (8) done, S2 and S3a done; **resumption: S3b, then S4, S6, S7, then 5.4 M4 and M5**). Morning list: (1) code 3.1 to 3.5, N1; (2) `tools/gen_cost_table.py`; (3) robustness no. 2 with durations per step; (4) V6.33.0 log at the head of `radar/rf/radar_model.py`; (5) correct 10 Hz → 100 Hz in the documentation; (6) compile the PDFs (Tectonic, in an old session scratchpad); (7) validation of the chain at 10⁵; (8) N3, refreeze, `JOURNAL.md`, "c, p"; (9) phase 6: S2 propagation, then S3, S4, S6, S7; (10) 5.4 M4 and M5.

**Bodies at their size in the 3D views, 8 November 2026** (the user's request): in addition to their symbol, the objects are drawn at their real size (`gui/sim_view.BODY_SHAPES`): SHIP as a cylinder 130 m long and 15 m in diameter, RV as a cylinder of 1.5 m by 0.5 m, both laid along their nose (attitude of the scenario, otherwise the rule of the class, `sim/geometry.NOSE_RULES`); DEBRIS and DECOY as spheres of 1 m. Global view and ship view (the own ship keeps its model). One mesh per class, its points relative to the camera's focal point (actor matrix in double precision: no jitter in float32 far from the origin).

**Scenario tool, four corrections of 8 November 2026** (the user's requests): (1) the "target" list of an attitude shows the ship under its name ("NISO") and the other objects of the scenario under their current name; no more groups (refused by the validation as attitude targets); the file keeps the identifier `ship`, only the display changes (also in the action line "toward NISO", the "around" field and the labels of the groups); (2) renaming an object or a group updates its references (`sim/scenario.rename_refs`: attitude targets, PN targets including `<groupe>#k`, "around" of the groups), which kept the old name; (3) the boxes of the vector of an impulse or of a thrust take the colours of the handles of the manoeuvre node (prograde, normal, radial; in rtn, the closest correspondence, exact for cross-track and on a circular orbit; nothing in inertial); (4) "Remove" button in red, separated from the add buttons. Checked off screen, not yet seen by the user in the application.

**RADARv6_RS replaces the application, 8 November 2026** (the user's request): the copy RADARv6_RS (real-time architecture, L1 to L5 done) becomes the application: commit `aa86f67` pushed to `main` (fast-forward on 8837d94, history intact), then pulled into RADARv6, where the work resumes; RADARv6_RS is no longer the working folder (it keeps a rewritten commit, do not push from it any more). Return point: tag `avant-RS-2026-11-08` on 8837d94, on GitHub (`git worktree add ../RADARv6_preRS avant-RS-2026-11-08` to consult it; `git revert --no-edit avant-RS-2026-11-08..main` to go back without rewriting). Tests: 24 scenario and attitude tests passed after corrections (1) and (2); full battery not rerun since.

**Performance of the simulator, C2, C3, C4 and J, 8 November 2026** (the user's request, reminder 6 of the working notes): measure first (numba cache warm, lunar scenarios 37 bodies 2 500 s, Jupiter 310 bodies 3 600 s, `TEST_MAX_LOAD` 1 011 bodies 600 s). The editor's preview (`sim/preview`, approximate mode) already takes 0.04 to 0.4 s: nothing to gain. The full calculation (`sim/run`: propagation at a step of 0.1 s, geometry, log) took 4.7 / 15.4 / 8.7 s. Leads retained by the user, all **bit-identical** to the old calculation on the three scenarios (positions, velocities, attitudes, passing distances, impacts, all the fields of the geometry), except J, which changes only the file format:
- **C2**: the gravity (two bodies, J2, Singer, the 51 other bodies) computed on all the cores (`sim/fast.gravity_par`, calculation of one object shared with `gravity` in `_gravity_row`) from `sim.parallel_min_rows` = 32 active objects (D, the user: measured crossover, 9.3 µs on one core against 8.8 µs at 32 objects; 219 µs against 32 µs at 1 011). A lock (`fast.PAR_LOCK`) prevents two simultaneous parallel calls (numba's "workqueue" layer, used without OpenMP or TBB, does not support them).
- **C3**: the whole RK4 step in a single compiled call (`sim/fast.rk4_step`, same operations in the same order as `LiveSim._rk4` and `_accel`). During a thrust (`burn` manoeuvre in progress on an active object), the step keeps the numpy path (`_accel`), whose frame changes cannot be reproduced bit for bit; none of the three scenarios has a thrust.
- **C4**: the geometry in blocks of `GEO_CHUNK` = 256 instants (D): states, ship attitude, ephemerides and shadow instant by instant, all the objects of all the instants of the block at once; the ship's attitude and its rotation rate per recorded step computed once (`_ShipAttitude`, they were computed four times per instant).
- **J**: **uncompressed** `.npz` log (`np.savez`): 0.07 s instead of 2.9 s for Jupiter, file about twice as large (148 MB instead of 77 MB per hour of Jupiter, 78 MB instead of 58 MB for `TEST_MAX_LOAD`); the compression gained only a factor of 1.4 to 2 (states in float64). Reading unchanged (`load_journal`), the old compressed logs can still be read.
- **Discarded, C1** (bodies with negligible tide removed, `TIDE_MIN_KM` rule of the preview): ×1.4 to ×3.4 on the propagation, but the PN guidance amplifies the deviation (539 m on a Jupiter RV at the end of the run, 1.3 m on the Moon, 0.3 m at 1 011 objects, instead of the 0.1 m promised by the rule): the passing distance may change. C2 gives most of the gain without deviation.

| Scenario | Propagation before → after | Geometry | Log | Full run |
|---|---|---|---|---|
| Moon, 37 bodies | 2.26 → 1.92 s (×1 305 real time) | 1.16 → 0.42 s | 0.35 → 0.01 s | 4.7 → **2.4 s** |
| Jupiter, 310 bodies | 9.72 → 4.38 s (×343 → ×822) | 2.01 → 0.88 s | 2.86 → 0.09 s | 15.4 → **5.4 s** |
| `TEST_MAX_LOAD`, 1 011 bodies | 6.05 → 1.85 s (×98 → ×324) | 0.68 → 0.41 s | 1.93 → 0.05 s | 8.7 → **2.3 s** |

The real calculation launched by "Record run..." runs this same full model: it goes just as fast (the editor has no computation front, see the correction of 10 November 2026 above). There remain, on the Moon, about 1 s in the kernel and 0.5 s in the attitudes; on Jupiter, about 2 s in the kernel. Tests: `tests/test_sim.py` 67 pass; `test_action_list` still expected "toward ship" instead of the ship's name ("toward OWNSHIP", correction of the targets by their name of 8 November), corrected. Leads still open: C5 (cache of the runs on disk, key = fingerprint of the scenario and of the parameter file), C6 (Pmiss: `round()` and `bank_mismatch_loss_db`, to be profiled on a mission), B (front limited to the bodies touched, awaiting a decision).

**Shared selection: click on an event mark, 8 November 2026** (the user's request: a click on a manoeuvre of a trajectory selects it in the action list and makes its node appear; more generally, a click on an element selects it in all the lists where it appears). The user's decisions: (1) according to the type of mark: impulse or thrust → the body in the tree, the line of the action list and the node; start of PN → the body and the "Homing guidance" line (no node); appearance or impact → the body alone; (2) the impulses and thrusts of a group are marked on its first member (#0) and select the group and the manoeuvre; a mark of another member selects the group (the clicked member stays selected in the view); (3) Scenario tool first, the Pmiss tool in a following step, after the inventory of its lists; (4) an attitude waypoint chosen in the list shows nothing new in the view (no attitude mark). Code: `gui/sim_view._marker_events` gives the origin of each mark (kind of the owner, its id, rank of the manoeuvre, −1: none); `_marker_at` finds the drawn mark closest to the click (global view, events displayed, upcoming marks, within `CLICK_PX`), retained if it is closer than any body; the signal `manoeuvre_picked(genre, id, rang)` follows `picked`; `gui/scenario_tab._pick_manoeuvre` chooses the line in the action list, which shows the node. Links already in place: body clicked in the view ↔ tree, multitarget → group of its first member, manoeuvre line → node. Test `test_manoeuvre_mark_selects_everywhere`; `tests/test_sim.py` 68 pass. Not yet seen on screen by the user.

**Overlapping labels of units out of view, 8 November 2026** (reported by the user, capture: an unreadable cluster of data boxes in the sky, for units absent from the screen). Cause: `vtkLabeledDataMapper` also draws the points located behind the camera, projected mirror-wise onto the screen; the placement of the boxes already ignored them (`front`), but their texts stayed displayed at their anchor. Correction at the source, for all the labels of the view (data boxes, event marks, names of the bodies, rings, axes): `gui/sim_view._Labels` empties, before each rendering (`StartEvent` observer), the text of each point behind the camera, and restores it when the point passes in front again; the text is rewritten only if this state changes. Test `test_labels_behind_the_camera_blank`; `tests/test_sim.py` 69 pass. Not yet seen on screen by the user.

**Segments of the preview trajectories, 8 November 2026** (the user's request: the orbit segments of the approximate mode are too visible, length divided by two): free step of the preview `sim/preview.PREVIEW_STEP_S` 30 → 15 s (one point recorded per free step). Measured cost: Moon 22 → 29 ms, Jupiter 200 → 209 ms, `TEST_MAX_LOAD` 138 → 139 ms (the fine steps of the guided objects dominate); the precision can only improve (30 s already stayed under 1 m of the integration at 0.1 s after one hour in low orbit). The path of the manoeuvre node keeps its step of 5 s (`tool.display.sim_node_preview_step_s`). `tests/test_sim.py` 69 pass.

**Performance, second pass: 3D view and opening of a scenario, 8 November 2026** (the user's request). Measurements M1 to M3 and M2b (real window):
- **M1, full calculation**: propagation Moon 2.0 s, Jupiter 4.4 s, `TEST_MAX_LOAD` 1.9 s. On Jupiter, about 2 s remain in the compiled kernel (floor of the full model); the position of the other bodies (1.1 s), the attitudes (0.56 s), the PN, the impacts and the small numpy calls (about 1 s) could still be compiled (Jupiter towards 2.5 s), to be checked bit for bit: not done.
- **M2, off-screen view**: a modification costs 30 + 10 ms (Moon) and 214 + 36 ms (Jupiter) between the preview and its display. During playback, most of the Python time of a frame was the recomputation of the orbits of the moons (`_body_orbits`), one scalar ephemeris per point.
- **M3, start-up**: about 1.2 s per tool (nothing to gain); **opening of the lunar scenario 4.2 s**, of which orbits of the moons 2.2 s (ephemerides 1.2 s, colour drawn from each map 0.84 s) and decoding of the maps 1.5 s.

Coded (display only, no effect on the calculation):
- **E1**: `sim/ephemeris.satellite_planetocentric_many_km`, the same formulas on an array of dates (`_kepler_many`, `_satellite_pole`); `gui/sim_view._orbit_rel_many` uses it for the orbits of the moons (`_orbit_shape`, points close to t). 41 orbits of 361 points: 360 ms → 3.3 ms, deviation from the point-by-point calculation at most 2·10⁻⁹ km.
- **E2**: the dominant colour of each map (`_body_color_of`) kept in `cache/ui/orbit_colors.json`, a local file excluded from the repository (`.git/info/exclude`), recomputed if the map (name, size, date) or the settings (`ORBIT_MIN_PEAK`, `ORBIT_HUE_SHARE`, solid colour) change.
- **E3**: `prefetch_maps()` decodes in advance, from the creation of the view and on `PREFETCH_WORKERS` = 4 threads (D), the maps that the global view puts up straight away (Earth, Moon, Sun in photosphere, planets, about 540 MB decoded, which end up in the VTK textures anyway); `_texture` and `_sun_texture` take the result (waited for if it is in progress). Corrected in passing: a duplicate `@lru_cache(maxsize=4)` decorator above `_body_color`.

| Measurement | Before | After |
|---|---|---|
| Opening of the lunar scenario (first display) | 4.2 s | 2.2 s |
| Opening of Jupiter | 1.5 s | 1.0 s |
| Playback frame, Python time (Moon / Jupiter, dates drawn over the whole run) | 14 / 22 ms | 9 / 13 ms |

**M2b, real window** (about 4 200 × 1 280 px): during playback, Moon 11.9 ms Python + 4.8 ms of rendering (about 60 frames/s), Jupiter 16.1 + 6.3 ms (about 45); in rotation, about 106 and 79 frames/s. No background calculation during editing (the preview covers the whole run). The 13 frames/s of the user's capture therefore do not come from slowness: the counter counts the renderings made in the last second, and a view that is still or turned slowly makes them only when the mouse moves. What remains, at opening: loading of the numba kernels from their disk cache (0.66 s), creation of the VTK textures (0.64 s), grid of the other bodies of the first preview (about 0.7 s, point-by-point ephemerides, shared with the full calculation: vectorising it would change its bits); isolated peak of 260 ms in rotation on Jupiter, not identified. `tests/test_sim.py` 69 pass.

**P1 to P3, the rest of the propagation step compiled** (8 November 2026, the user's agreement): P1 `ThirdBodies.positions3` / `fast.grid_at3`, the other bodies at the three instants of a step (start, middle, end) in one compiled call (same bits as the numpy interpolation, checked on 15 286 instants); P2 `fast.fleet_step_all`, the selection of the attitudes done in the kernel, Python only when a waypoint falls due (`Fleet._next_min`) and for the events; P3 the per-row arguments of the RK4 step kept as long as the active and guided rows do not change (`LiveSim._glue`, forgotten at `restore`, Singer taken again at each step), `fast.impacts` (norm summed in numpy's order) and `fast.pn_update_all` (selection in the kernel). The path without numba is unchanged. Comparison with the previous version on the three scenarios: positions, velocities, attitudes, impacts, guidance, passing distances and events bit-identical.

| Full propagation (after warm-up, best of 2) | Before | After |
|---|---|---|
| Moon (37 bodies) | 2.03 s | 1.09 s |
| Jupiter (310 bodies) | 4.50 s | 2.60 s |
| TEST_MAX_LOAD (1 011 bodies) | 1.93 s | 1.38 s |

**Plots at high zoom** (8 November 2026, bug reported by the user, commit 99e0ad4): disordered trajectory segments seen up close. Cause: the GPU draws in single precision around the centre of each plot (VTK, automatic shift set once); a trail of 4 000 km is rounded in steps of about 0.1 m, which gives zigzags seen from a few metres. Correction: the dynamic plots (`_poly`) take a mapper whose buffer is shifted to the camera's near plane and redone when the camera moves (`_near_camera_precision`, `NEAR_PLANE_SHIFT_SCALE`); colours and transparency identical to the pixel. Extended the same day to the symbols (squares of a few millimetres seen up close, crushed at hundreds of km from the origin) and to the shapes of the objects (until then precise only around the focal point at the time of the plot). Commit 3815328. **Checked on screen by the user** (8 November 2026): trajectories, symbols and shapes sharp at high zoom.

**Time profile along the flight plan, framing (10 November 2026, night; option A, set aside the same day and resumed)**: the mission preparation judges a radar configuration along the flight plan of the linked scenario, each instant with its own optimal plan (no aggregation to the worst case: the user's decision, the worst case loses performance in the good attitudes), and considers it good by its **availability**. Made possible by the day's work: the fast estimate accurate to about 20 % (cost profile per volume) and the final allocation rule at each instant. The user's decisions (recommendations retained, "recos"):
- **P1 sampling**: one instant at each attitude point (start and end of rotation), then as soon as the attitude has turned by **2°** or the central body seen from the ship has moved by **2°** (lesson of G1: the ground moves with the orbit even without a manoeuvre), and at most every **60 s**.
- **P2 state of a volume at an instant** (same states as the verdict, **by the resources**): **held** (ρ = 1, revisit held); **degraded** (ρ_min ≤ ρ < 1, revisit held); **lost** (revisit given up, or volume entirely out of coverage). **The coverage hole is a separate measure** (the user's decision after the first profile, 10 November 2026, night: with the rule first retained, "lost" beyond 0.5 % of hole, S03 of the demonstration was lost half of the time with at most 23 % of hole; all the losses came from the coverage, none from the resources): share covered at each instant, mean over time and minimum; `tool.profile.hole_max` removed.
- **P3 availability**: at first only displayed (share of the time held / degraded / lost per volume, longest interruption relative to the RR); a threshold per volume (for example 99 % and no interruption longer than 2 × RR) will come later, as an option.
- **P4 exact calculation**: at the instants where the fast estimate signals a loss (worse state, or ρ of a volume dropping by more than **0.5 dB** in energy relative to the previous instant).
- **P5 ceiling**: **8 exact calculations** per profile, adjustable by the operator; beyond that, the 8 strongest losses.
- **P6 expected cost**: about 0.2 to 0.3 s per instant in fast estimate (≈ 5 min for 1 000 instants, parallelisable), plus the signalled exact calculations (1 to 8 min each).
- Reminder of the earlier decisions (10 November 2026): "Profile" tab next to Results, timeline per face and per volume, table of events, a click sets the instant of the mission preparation; help with the choice of attitude (option B) rejected (the attitude is imposed by constraints other than the radar).
- These decisions also answer the questions of the "judgement by availability" (criterion "held", required availability, sampling step). Still to be decided at coding: the output format (separate file or in the result) and the coverage map over time on the sphere.
- **T1 and T2 coded (10 November 2026, night)**: `radar/estimate/time_profile.py` (sampling, evaluation of each instant by the fast estimate, availability, events and signalling; settings `[tool.profile]`, outside the fingerprint of the cost table); "Profile" tab (`ui/suite/profile_tab.py`, second mode of the window: state timeline and coverage band per volume, loads per face and per resource with the ceiling, availability and event tables, a click brings the mission preparation back to the instant; profile kept next to the mission, `<mission>.profile.json`, reloaded when its fingerprint matches). Trial on `gauge_demo_mission` (test values): 223 instants over 5 560 s, 109 s (0.49 s per instant); S01 held 94.8 % (lost 5.2 %: entirely out of coverage, longest interruption 186 s), mean coverage 66 %; S02 to S04 held 100 %, mean coverage 96 / 89 / 100 %; 2 instants signalled. 3 targeted tests (`test_profile_*`). What remains: T3 (exact calculation at the signalled instants), and the trial of the tab on screen by the user.

**Clarity of the mission preparation interface, first batch U1 to U5 (11 November 2026, the user's request: "really unclear interface"; the proposals made, all five retained)**
- **U1 a single document, the mission**: the File menu offers New / Open / Save / Save as for the mission (they existed only as keyboard shortcuts), the import (CSV or JSON, not saved) and the exports in an "Import / Export" submenu (Results: "Export" submenu); the linked scenario becomes the mission's "Flight plan (linked scenario)" ("Link a scenario..."); the derived files (scenario log, profile, recalibration, cost profiles) remain caches managed by the tool.
- **U2 a single main button**: "Calculate: exact (t = … s)" or "Calculate: flight plan", its arrow selects the other; the last choice is remembered; "flight plan" opens the Profile tab and launches the profile; the tab's button becomes "Recompute".
- **U3 source badge** (`gui/controls.source_badge`): **ESTIMATE** (grey, fast estimate not recalibrated), **ESTIMATE · recalibrated** (blue), **ESTIMATE · computing** (ochre, cost profiles being computed, the table in the meantime), **EXACT · t = …, computed …** (green); on the "Live load" bar (the gauge uses the same figures, stated in the tooltip), at the top of Results and of Profile.
- **U4** a single "zones F1-F4" switch for the areas of responsibility of the four faces (the scenario editor already had a single one).
- **U5** the view opens in Global mode as soon as a flight plan is available (linked scenario or navigation with an orbit), otherwise in sphere mode.
- The same day, following remarks by the user: the energy bar of "Live load" stacked (permanent in grey, tasks in colour, power written, e.g. "87.3 kW (+16.6)": the permanent load of about 71 kW per face hid the variation of the tasks); the small loads with decimals; a time scale in the Profile timeline (steps of 1, 2 or 5 × 10ⁿ, in minutes beyond 10 min) and each load curve on its own scale, its maximum in the label.
- Other interface concerns announced by the user: to be collected as they come.

**Default reallocation of the surplus (11 November 2026, the user's decision)**: `tool.global_opt.realloc_mode` changes from `NONE` to **`PRIO_SEARCH`**: once everything requested is served, the surplus shortens the search revisits (common factor, down to `rr_min_s`, 1 s by default) up to the load ceiling; the margin is now only the share above the ceiling (20 %). `NONE` remains available for a mission that wants to keep the surplus free (mission setting). Reminder: in shortage, the order of the levels and the uniform service of the rule do not depend on the mode (D2). Consequence: all the test missions (none sets its mode) switch to margin reuse: results and run durations change, N3 and refreeze to do (on the date chosen by the user).

**A single file per mission and simplified File menu (11 November 2026, the user's request: "store everything in a single mission file", menu a "nightmare to understand"; the recommendations made applied)**
- **The mission file contains everything**: the mission (volumes, settings, navigation); the **copied flight plan** (`flight_plan`: the scenario, its source, the import date; the Scenario Editor remains the tool that creates it, the mission keeps a copy of it, "Flight plan from a scenario..." replaces it); the **last exact calculation** (`results`: the result, its time, the instant, the signature of the computed mission; a partial result is not kept); the **profile** along the flight plan (`profile`, with its fingerprint; the `<mission>.profile.json` file abandoned). `scenario_link` now keeps only the instant `t_s`.
- **The flight plan log is a cache** (`app/cache/sim/flight_plans/`, outside the repository): the copy is written there under a fingerprint of the scenario and of the parameter file, its run computed next to it (the editor's `sim.run`) when it is missing, without asking; on import, the already computed run of the scenario file is copied there.
- **Old format** (a link to a scenario file): converted on opening (scenario copied into the mission, run copied), the mission marked modified so that it is saved in the new format.
- **Reopened result**: when a mission whose exact result still matches (same signature) is opened, the Results tab is reopened **without locking** the preparation (a choice made during the implementation, reported to the user); a modification of the mission marks it "**EXACT · OUTDATED**" (red-brown badge). A launched calculation keeps the locking as before. Closing Results no longer asks to export (the result is in the mission).
- **File menu** (the same whatever the mode): New; Open... (a `.json` mission, or a `.csv` opened as an unsaved mission); Save; Save as...; Flight plan from a scenario...; Export ▸ (Mission as CSV, and with a result: Results as JSON / CSV); About. Ctrl+S saves the mission in all modes. Cause of the unchanged menu seen by the user: `PrepTab.file_commands` was defined twice (the second definition, the old one, prevailed): duplicate removed.
- **Closing question**: "Save the changes to the mission?" (Save / Don't save / Cancel) instead of "Discard the unsaved changes?" (Yes / No), also in the Scenario Editor.
- **Scenario Editor**: reads without change a mission in the new format cited by a scenario (`infra.mission.load_mission` ignores the added sections); its view leaves aside the flight plan, the result and the profile (the mission is copied into it at each rebuild of the volumes). Checked in a real window: mission read, 4 volumes drawn.
- Checks (real windows, 11 November 2026): `gauge_demo_mission` (old format) converted, saved, reopened from the cache without being marked modified; `mission_example` with a stored exact result (file of 209 KB), reopened with Results not locking, "OUTDATED" after a modification.

**Range gauge as volumes (11 November 2026, the user's request: "the limits of the volume must be displayed, and not only the outer face")**: at true scale (global view and editor), the gauge drew only the shell (green at the range held, red where it is missing) and the outline at the requested range. From now on (`radar/rf/geometry._gauge_walls`, `lateral_edges`, `build_gauge_outline_km`): the **held part** is a green volume closed by its walls down to the ship (all faces merged: no wall at the junctions between faces); the **missing part** is closed by red walls between the held range and the requested range (down to the ship in the coverage hole, where the held range is zero); at the horizon, the band of the tangent cone; the **edges**: the outline at the useful range (it follows the ground) and the lateral edges from the ship to the corners of the volume (points where the outline turns by more than 30°, D). Sphere mode unchanged (the volumes there are surfaces on the sphere). Checked without a window (volume of 3 000 km, Earth seen from 400 km, ρ = 0.9): walls down to the ship, 4 lateral edges for a box, rendering as expected.

**A single working file for the Scenario Editor and the mission preparation (11 November 2026, the user's request: having to load `gauge_demo.json` in the editor and `gauge_demo_mission.json` in RMP is "contrary to the logic of a single working file"; RMP, scenario and real-time player will probably be merged; the recommendations made retained)**: replaces the provisional format of the morning (mission + `flight_plan` section). The working file is the **document** of `sim/document.py` (framed on 29 October 2026, kept outside the interface until now): `{"format_version": 1, "mission": {global, sectors, t_nav_s}, "scenario": {...the complete scenario...}}`, plus two optional sections computed by RMP, `results` (last exact calculation) and `profile` (profile along the flight plan).
- **Each tool writes only its own sections** (`document.save_sections`: the file reread, the other sections kept as they are on disk, atomic write): the Scenario Editor the `scenario` section; RMP `mission`, `results`, `profile`, and `scenario` only when it has imported or removed one ("Flight plan from a scenario...", "Remove").
- **Both tools open on the same file**: when coming back to the foreground, each one rereads the file if the other has modified it; RMP reloads the flight plan (without marking the mission modified; "flight plan reloaded" displayed); the editor reloads its scenario if it has no modification in progress (otherwise it says so); the volumes drawn by the editor come from the `mission` section of the same file.
- **Earlier files**: a standalone scenario file still opens in the editor and becomes a working file when saved (its named mission, if it names one, is integrated into it); an old mission file (link to a scenario) or one in the provisional format opens in RMP, converted (saved in the new format). `truth.scenario.load` and `sim.run` read the `scenario` section of a working file (the editor's run is written next to the file).
- `gauge_demo_mission.json` converted into a working file.
- Checked in real windows (copy of the demonstration): RMP opens the file (flight plan, 4 volumes, not modified); the editor opens the same file (scenario, 4 volumes read from the mission section); a modification saved by the editor touches only `scenario`; RMP reloads it; a save by RMP keeps the editor's scenario.

**"Per-face budget" panel removed (11 November 2026, the user's request: duplicate of "Live load")**: the four groups of bars (energy, transmission time as a lower bound, average power, tracking margin) of the mission preparation column, computed with the old cost table (overestimate of about ×150 on `mission_example`), are removed, together with the two alerts that read their bars ("energy over-subscribed", "tracking margin < 10 %"). The calculation that filled them remains for the range alerts (directions out of range, tracks out of Ku range). The load of the faces is read in the "Live load" bar under the view (allocation rule, cost profiles, recalibration).

**Reading of an exact calculation and consistency with the fast estimate (11 November 2026, gauge_demo, S01 at 20 000 km)**: the exact calculation gave the search of S01 held (lowest range 20 286 km, F3 at 17 % of its reference, about 320 kW drawn; the fast estimate about 350 kW, agreement within 10 %) but the mission **NOK**: "no admissible confirmation mode" for S01 (confirmation probability < 0.9995 even with 15 dB of margin), whereas the "Live load" bar said OK. Corrections (with the user's agreement):
- **Confirmation in the fast estimate** (`radar/track/tracking.confirmation_feasible`): the confirmation statistics of the exact calculation (ConfirmStats, K2 to K9) depend neither on the range, nor on the off-boresight angle, nor on the energy; they are evaluated for each spacing of the search beams that the optimiser can choose (`beam_spacing_options_hpbw`, 1.3 to 2.0 HPBW), in the computation of the cost profile (background, cache; profile format 3). No spacing: the volume is **not tenable** (confirmation is P2, never shed; NOT_TENABLE state of the bar, alert); only some: warning, the exact calculation decides. Checked: S01 not confirmable at any spacing (agrees with the exact calculation), S03 only at 2.0 HPBW (the spacing the exact calculation had retained), S02 and S04 without remark; 31 s in the background on the first computation, instantaneous afterwards. The Ku range and the Ku scan limit remain with the exact calculation.
- **Verdict**: the "Saturation at the specification" line displays the reallocation mode of the mission (it displayed the default mode).
- **Results tab**: all energies as a percentage of the **face's own limit** (8 MW power supply or operator's ceiling), the basis of the verdict; the columns say so; "avg power" renamed "search TX power". Previously, the same face displayed 17 % (reference of the face) and 4.9 % (its limit).
- Also on this day: the out-of-reach range (maximum range at full pulse per off-boresight angle, in the cost profile) caps the gauge, puts the bar in DEGRADED and feeds the alerts; the range alerts never again take up the verdict of the old table ("range check pending" while a profile is computed, automatic update afterwards); the energy bar displays "served / requested" in case of overrun; the calculation box stays open until the end and names each stage (passes of the global optimiser, confirmation, reallocation).

**3D labels of the volumes on two lines and gauge active at start-up (11 November 2026, the user's requests)**:
- Each volume carries a two-line label, in sphere mode as in global mode: **what is requested in grey** ("S01  R=20000 km  RR=30 s"), **below it what is achieved** ("worst 20000 km  RR 1.57 s"), **green** when the worst-case range and the revisit are held (and, in the estimate, the confirmation possible), **red** otherwise. Sources: in the mission preparation, the live estimate at the displayed instant (`cost_estimate.live_allocation`, key `achieved`: held range ρ × R, capped by the reachable range, held revisit); in Results, the exact calculation (worst-case range, revisit within the mission, no NOK or DEGRADED line of the volume in the verdict).
- Implementation (`gui/view3d.LineLabels`): a VTK label has only one colour; two superimposed labels are not displayed (the placement hides overlaps) and an empty first line is removed. Each line is therefore a 2D text (`vtkTextActor`) placed on screen under the previous one before each render, from the 3D point of the volume, hidden behind the camera, black background at 75 % in sphere mode.
- The **range gauge** ("range gauge") is active at the start-up of the application.
- All the work of 11 November 2026 committed and pushed (`c020a38`) **without automatic tests** since the previous commit: interface tests and N3 (refreeze expected: the default `realloc_mode` = PRIO_SEARCH changes all the test missions) to be run.

**Continuation of 11 November 2026 (evening): labels, relief of needs already covered, renderings, visible calculations (the user's requests)**:
- **3D labels**: the second line is coloured only by the range and the revisit (green if held or better); impossible confirmation moves to a **third red line** "no confirmation (Ku) beyond ~X km". Terrain mask: a volume cut by the ground displays "ground min-max km". Cause of the limit: "(reach limit)" (range out of reach even at full power) or "(power limit)" (shared power). Correction: the worst-case range equals **ρ × min(requested R, reachable range)**; it equalled min(ρ R, reachable) and stayed frozen at the reachable range as long as ρ ≥ 0.8 (S01 did not move with its priority).
- **Maximum range of the Ku confirmation**: when no confirmation mode is admissible, the largest range where one becomes admissible is searched by bisection (the range enters only through the spacing of the approach looks v RR / R), in the cost profile (profile format 4, ~60 s in the background per volume concerned); it is given in the alert and the label (gauge_demo, S01 requested at 45 000 km: ~11 200 km).
- **Relief of needs already covered (A) and test at the served power (B)** (the user's choice, questions of 11 November 2026):
  - Order of the volumes: (priority level, place in the list). A volume is relieved only by a volume before it (never by a less prioritised one; between equals, the first in the list keeps the load) and only where that one still scans itself: a direction is never left to nobody. Relief under `cover_min` ignored.
  - B: "A covers B's need" is judged with what the allocation serves to A (range × ρ, held revisit), and no longer at its reference power; also for the "X % of need met by Y" findings of the preparation.
  - Mechanism: the relieved area is an internal key of the volume, `_relief` (compressed, readable at any grid resolution), which all the masks (`optimizer.Sphere.mask`) remove; it is never saved and does not enter the key of the cost profiles.
  - Fast estimate (`cost_estimate.live_allocation(relief=...)`): allocation without relief (served shares), relieved area computed in the background and cached (`redundancy.relief_cached`), then allocation without the relieved directions. Exact calculation (`optimizer.run`): after a first complete pass, relieved area with its plans and served shares, then only the relieved volumes re-planned (the others' own plans reused), global passes and allocation redone. Setting `[tool.redundancy] relief = true`.
  - Checked on gauge_demo_mission: S04 relieved by 14.6 % by S03 in the estimate and in the exact calculation (warning "taken out of its budget"); loads almost unchanged (S04 small); the exact calculation goes from ~560 s to 830 s (the global passes re-plan all the volumes). To examine: estimated revisit of S04 at 7.3 s for 2 s requested (comparison with `relief = false` to do).
- **Gauge renderings** (global view, Moon, rect volume): the points of the horizon line (tangent radius) were judged at random "ground" or "sky": sky edge falling back to the ground, ground points sent off to the full range (needles, stair-step edge, dust). On the ground side, nothing beyond the horizon distance; on the sky side, the edge on the horizon takes the sky range; a single shell per side of the horizon (faces merged, pinholes plugged, each vertex at the best range of the faces that share it). Measured without a window: from 315 holes and 1 212 needle triangles to none. On-screen check to do.
- **Visible calculations**: the redundancy test (~60 s) ran in a thread of the window and froze the interface (the GIL); it runs in a separate process (same findings, checked). The ESTIMATE badge becomes the progress bar of any estimated calculation in progress (`radar/estimate/background.py`: cost profiles, relieved area, redundancy test; progress estimated from the duration of the last ones), and changes to "computing · updating" before the update done on the window thread (~1 s). The box of the exact calculation also names the relief, the final redundancy test and the verdict (the time attributed to the "saturation table" was that of these unnamed stages).
- **Interface**: the "Flight plan" group removed from the panel (duplicate of the playback bar; "Remove the flight plan" in the File menu, its alerts in the Alerts list); a typed value is taken only on validation (Enter, Tab, leaving the field), no longer at each digit; global view of the preparation without selection square or orbital nodes, double-click on OWNSHIP to recentre it.
- Committed **without automatic tests**: interface tests, N3 and refreeze (the relief changes the missions where volumes overlap) to be run.

**12 November 2026 (night and morning): model V6.38.0, complete relief, renderings, interface (the user's requests)**:
- **Listening duration of the search looks** (V6.38.0, `radar/plan/compute.look_cost`): a look listens until the return of the echo at the range of its volume; a single pulse was counted as 1 ms (its "PRI" between two pointings, the reception windows remaining open in parallel), i.e. ~150 km. Samples, range cells, buffer memory and throughput follow. `mission_example`: S operations ×38 per face, load still negligible (modelled capacity ~4·10¹⁸ op/s per face, point to review separately). The Ku looks (known range) unchanged.
- **Extended listening of the volume that relieves another** (the user's choice: only in the common volume): the share of its positions in the relieved directions listens up to the range of the relieved volume (`relief()` gives this share per covering volume; the exact calculation passes it to the computing budget). TEST_MOON_BASIC (SP 800 km covering S01 2000 km): 9 % of the positions of SP, operations ×3.5.
- **Relief: the search only, not the targets** (defect found by N3 on `mission_redundancy_demo`): a relieved volume keeps the Ku confirmation (P2) and the tracking (P3) of its targets over its whole volume, in the fast estimate and in the exact calculation; a volume relieved entirely is "RELIEVED" (its own plan kept for the Ku budget, its search at zero cost), OK line in the verdict ("need met by … (relief)"), its confirmation judged separately. Before: NO_POSITIONS status, false NOK "plan", and its confirmation and its tracks absent from the balance (optimistic).
- **Ku bug fixed** (old, revealed by TEST_MOON_BASIC): the Doppler residual of the surface clutter (a tuple) multiplied as is; any exact calculation with a surface within range, a known closing speed and a consistent Ku look crashed (`radar/track/tracking._clutter_gain`).
- **Gauge renderings**: ghost cone towards the Moon (ring-shaped slit 3° below the horizon: refinement of the band alone not stitched; now conforming refinement of the band, the neighbours cut into 2 or 3); dead zone drawn in red (its walls belong to the missing part); cones and fans towards a body out of range (the body is no longer taken into account beyond the range of the volume; horizon tolerance 0.1°); entirely relieved volume green like its label (relieved area read by the gauge, widened by one cell); dark bands on a cone (notches at the seams of the faces: the shell is now built in one piece, each point to the face that scans it best). Checked without a window (meshes: no spurious wall, no hole); on-screen check to do.
- **Interface**: ESTIMATE badge of fixed width (text truncated, full on hover); "updating" and wait cursor painted before an estimated update (launched 30 ms later); "Opening …" window when opening a file (preparation and Scenario Editor); the fast estimate is no longer computed twice per input (same calibration for the alerts and the load bar: ~1.8 s less on a large case); percentage always displayed in the list of volumes ("100 % of need met by SP", no more "!"); scenario editor: step of the trajectory plots set by the turn (1° per segment for the fastest body, budget of 400 000 points), scenario name proposed on saving.
- **Measurement of the interface freeze** (TEST_MOON_BASIC, SP over the whole sphere): estimate 1.8 s, gauge meshes 0.9 s (sphere) + 1.3 s (global), ~1.1 million cells to render. Decided follow-up: the estimate and the meshes in a permanent computing process, the previous result displayed in the meantime; then the lightening of the displayed geometry (roadmap).
- **Tests**: N3 (111.6 min): 13 failures, including 3 tests to adapt to the PRIO_SEARCH default and to the relief setting read at loading, and the bug of the entirely relieved volume; cases recomputed, snapshots refrozen (see `tests/snapshots/JOURNAL.md`).

**12 November 2026 (afternoon): estimate off the window thread, bands of the cones (the user's requests)**:
- **Fast estimate in a permanent computing process** (stage 1 of the decided follow-up, `radar/estimate/cost_estimate.live_allocation_async`): the 3D view, the preparation and the global view immediately receive the result of their inputs if it is known, otherwise the last one received (marked "stale"); the ESTIMATE badge shows the calculation in progress (`radar/estimate/background.ESTIMATE`); a still incomplete estimate (profiles, relief) is requested again every 3 s; the views are redrawn only if the result changes. Checked without a window: first call 23 ms, result identical to the direct calculation, an input responds in 0 ms. Remaining (stage 2): the gauge meshes in this process.
- **Dark bands and red lines on the cones of the gauge**: the coverage margin that locates the edge of the dead zone used the areas assigned to the faces (sharing planes at ±45°); each seam between two faces passed for this edge (green walls missing, red walls down to the ship). It is now measured on the scan cone of each face (`radar/rf/geometry.scan_margin`), like the fast estimate. Checked without a window (TEST_MOON_BASIC, S01 at 1 498 km: walls over 360° in one layer; SP, TEST_MOON_BASIC t = 0, rect, cap 70° unchanged); on-screen check to do. No computed value changes (display only), but `radar/` modified: the case cache is invalidated.
- **Ku confirmation clusters of 61 and 91 beams** (V6.39.0, the user's choice among clusters / margin / confirmation in S; `[tool.confirmation] ku_cluster_rings = [2, 3, 4, 5]`): TEST_MOON_BASIC diagnosis (S01 and S02, 15 000 km, RR 30 s, 5 000 m/s, 500 m² Swerling 1): failure 5.9·10⁻⁴ for 5·10⁻⁴ allowed; angular cause (q = v·RR/R = 0.01: early and weak first detection, S angle error of several Ku beams; perfect angle or detection at the dimensioning SNR: negligible failure; more attempts: no effect, same angle error). Failure with 61 beams 2.5·10⁻⁴, with 91 3.7·10⁻⁵. Set aside: 20 dB margin (1.7·10⁻⁴, more energy at each confirmation), pointed confirmation in S (5 dB, 3 attempts: 2.7·10⁻⁵; mode to be modelled, and the first Ku tracking look would find the angle error again). The optimiser keeps the cheapest cluster that holds the requirement. Values changed for the volumes that choose it: snapshots to refreeze at the next N3.
- **`velocity` volume frame** (V6.40.0, the user's request: cover the path of the ship): X = velocity of the ship exactly, Z = normal to the orbit (r × v), Y = Z × X (towards the central body on a circular orbit); the direction of motion is at phi 0°, eps 0° on any orbit, independently of the attitude (`rtn` departs from it by the flight path angle γ, zero only at the apsides and on a circular orbit). Requires the orbit, like the other orbital frames. Use: a cap centred on phi 0°, eps 0°. Remark: it covers the objects on the trajectory, not all the collision threats (they arrive along the relative velocity). No test case uses it: snapshots unchanged.
- **`two_dir` and `track` frames removed** (V6.41.0, the user's decision after review of the frames): both are fixed in the sky like `inertial`; a `track` cap is an `inertial` cap centred on the right ascension and declination of the designation (radius k·σ given by the operator); `two_dir` served only to orient a band along a fixed inclined plane (ecliptic…), with no requested use (to reopen through an optional "band pole" on `inertial` if needed). Kept: `ship`, `inertial`, `equatorial`, `rtn`, `velocity`, `limb`. Parameters `tracking.track_frame_k` and `tool.frames.two_dir_min_sep_deg` removed. Test case `mission_frames`: the AXIS volume (cap of 10° on the main direction of `two_dir`) becomes the equivalent `inertial` cap (RA 344.542°, Dec 50.554°). An old mission file with one of these frames is refused ("unknown frame").

**12 November 2026 (night): preparation interface, relief recast, freeze fixed, performance study (the user's requests)**:
- **Window freeze fixed** (`radar/estimate/cost_estimate._A_LOCK`, lock made reentrant): the automatic relaunch of the estimate (every 3 s as long as it is incomplete) submitted the calculation under this lock; an already finished calculation immediately executed its callback in the same thread, which requested the lock again: the window stayed frozen (found by the performance study: main thread blocked more than 20 min).
- **Navigation when opening a working file** (`gui/prep_tab._relink`): the mission received only the instant `t_nav_s`, without navigation or sky, until "Use this instant"; the exact calculation and the overlap check then ran without orbit, without attitude and without central body (the overlap percentages displayed until then were wrong for the non-`ship` volumes). Fixed: navigation and sky of the instant applied on opening.
- **Navigation panel read-only** (manual input removed: the navigation comes from the flight plan or from the mission file); it follows the instant displayed by the playback and recalls the instant of the mission (that of the exact calculation), in red if they differ.
- **Relief recast, model V6.42.0** (`radar/plan/redundancy.relief`): the old rule depended on the order of the list (design error pointed out by the user: a relievable volume added after the relieving volume). From now on all the volumes are compared pairwise in both directions; A relieves B where it holds B's need with a higher priority, or at equal priority in one-way cover, or in mutual cover if it costs less there (energy of a position / beam cell / served revisit; tie: the identifier); only where A still scans (resolved by passes; remaining conflict: both scan). Not tested; values of the cases with overlap to refreeze.
- **"show effectively played"** (switch of "Watch sectors"): displays only the played part of each volume, the relieved part removed (`radar/rf/geometry.sector_margin`, display key `_played_relief`), a volume relieved at 99.5 % or more hidden entirely; sphere and global view. **Open defect**: on TEST_MOON_VELOCITY_FRAME at t = 3332 s the relief equals 100 % for S02 and S03 (by SP) but the global view still displays them. Also to check: SP (1 m² at 800 km) judged to hold the need of S02 (500 m² at 8 000 km) at its served revisit of 2.95 s.
- **Interface**: 3D options identical in both modes, aligned on a two-column grid (Display; Scenario objects and Orbits, these two sections only with a scenario); orbits of the global view can be hidden as in the scenario tool (planned trajectory; all orbits and orbital velocity vector off by default); outline of the volumes green / red according to the held state when the gauge is on; power ceiling in "Mission settings"; id field as a text field; File menu: "Flight plan from a scenario", "Remove the flight plan" and "Export mission as CSV" removed, "Radar configuration ▸ Import / Export" added (volumes and mission settings, without navigation or sky, in `scenarios/radar_configs`, the import replaces after confirmation).
- **Scenario `scenarios/TEST_MOON_VELOCITY_FRAME.json`**: TEST_MOON_BASIC with S01-S03 in the `velocity` frame, aiming towards the front of the motion (phi0 = 0°, set by the user; reference for the tests).
- **Performance study** (off screen, TEST_MOON_BASIC, global view, gauge on; the user's app was running at the same time): a complete rebuild at an instant freezes the window ~4 to 15 s, of which ~88 % in `geometry.build_range_gauge` (VTK `fill_holes` and cuts, `_gauge_walls`), triggered at each instant by the global view (`set_time` → `_draw_volumes`, the non-`ship` volumes rotating by more than 0.5°); a modification of a volume freezes ~9 s; the fast estimate takes 80 to 140 s to come back complete (profiles and relief recomputed); the overlap check exceeds 3 min each time since the mission has its sky (complete optimiser per pair, without cache). Leads: gauge meshes off the window thread and lightened (hole filling, walls); overlap check cached per volume or based on the fast estimate. Reusing a gauge when the volume rotates: set aside (the user: the distribution over the faces and the off-boresight angles change the performance).

**Work in progress as of 12 November 2026, end of night (to resume; nothing of what follows is committed after f0eea02 at the time of writing)**:
- **Relief and reallocation (in progress)**:
  - Recast rule (V6.42.0, above): not tested; N3 and refreeze to do (the last N3 took 155 min).
  - **Open question, to be decided by the user**: the relief is judged at the *served* revisit. TEST_MOON_VELOCITY_FRAME diagnosis at t = 3332 s: SP (1 m² at 800 km, requested RR 30 s) is served at RR 2.95 s by the PRIO_SEARCH reallocation (free margin); at this revisit it reaches 9 277-9 472 km on the target of S02 (500 m²), beyond the 8 000 km requested, hence S02 and S03 relieved at 100 % by SP; at its requested revisit (30 s) it reaches only 7 220-7 358 km and would not relieve S02. The relief therefore depends on the free margin and would disappear when the mission becomes loaded. Recommendation: judge the relief at the **requested** revisit (prudent, independent of the reallocation).
  - Divergence to explain to the user: the overlap check (percentages in red in the list) is judged at the reference power, the relief at the served power; the two can differ (46 % against 100 % for S02).
- **Interface to finish**:
  - "show effectively played": the global view still displays S02 and S03 although the relief equals 100 % (diagnoses redone on the morning of 12 November, volumes towards the front, new rule V6.42.0, t = 3332 s: **relief** SP 21 % (by S03: mutual cover, S03 less costly), S02 46 % (by S01 and SP), S01 and S03 0 %; pair-by-pair covers unchanged (SP holds 100 % of S02 and of S03 at its served revisit 2.95 s; S01 holds 46 % of S02 and 20 % of S03; S02 45 % of S03; S03 38 % of SP; S02 16 % of SP; nobody holds S01). **Display**: the option does act (SP and S02 redrawn, S01 and S03 unchanged; no volume relieved entirely, therefore none hidden); but the cut creates walls along the edge of the relieved part, from the ship up to the range (drawn surface increasing: S02 260 → 306, SP 9.9 → 11.8 million km²); these walls follow the cone of the relieving volume (S01 for S02) and visually mask the relief: this is the effect seen by the user. Proposed correction: in "effectively played" mode, no walls at the edge of the relieved part (only the shell at range and the volume's own edges). The hiding of a volume relieved entirely could not be rechecked (no case at 100 % with the new rule)).
  - Performance of the preview (study of 12 November, above): proposed order (1) rebuild only the visible view and only the modified volumes (cache per volume in the global view, hidden view marked to be redone); (2) gauge and volume meshes in the computing process; (3) lightened meshes (hole filling, walls); (4) overlap check cached per volume or based on the fast estimate; (5) relief recomputed only beyond a change of geometry (approximation to be quantified with the user).
  - On-screen checks requested from the user, done only off screen: 3D options grid, Navigation panel, green / red outlines, export / import of radar configuration, reduced File menu.
  - `scenarios/TEST_MOON_VELOCITY_FRAME.json`: S01-S03 aim towards the front (phi0 = 0°, set by the user and saved; it is the reference for the tests).
  - Code that became unused (reduced File menu): `load_scenario`, `unlink_scenario`, `_on_export` of `ui/suite/prep_tab.py`, to be deleted if the user wants; entries of 11 November of this document that cite these commands.

**12 November 2026 (resumption): relief judged at the requested revisit, walls of the "effectively played" mode (the user's requests)**:
- **Relief and overlap test judged at the requested revisit** (model V6.43.0, `radar/plan/redundancy.judged`, the user's choice on recommendation): "A holds B's need" is judged with the share of range that the allocation serves to A (never beyond 1) and the **requested** revisit of A, or the one it holds if it is slower; a revisit faster than requested comes from the free margin (PRIO_SEARCH) and would disappear when the mission becomes loaded. Same rule for the tie-break by cost (`_cost_cells`). TEST_MOON_VELOCITY_FRAME t = 3332 s (all served RR 2.95 s for 30 s requested): relief SP 9 % (by S02), S02 46 % (by S01), S03 100 % (by S01, S02, SP); SP no longer relieves S02.
- **Gap between overlap test and relief**: the cause was not the reference power (both receive the served shares since 11 November) but the served revisit, and a test of more than 3 min displayed with older served shares. With the new rule, at the same instant, the two give S02 46 % / 46 %, S03 100 % / 100 %; there remains SP 16 % covered against 9 % relieved: the test adds up everything the others cover, the relief arbitrates (priority, mutual cover, cost, a volume relieves only where it still scans). Legitimate gap; solution proposed to the user (see the reminders).
- **"show effectively played": no more walls at the edge of the relieved part** (`radar/rf/geometry.relief_edge_function`): neither walls (green and red gauge, executed volumes) nor outline along this edge; only the shell at range and the volume's own edges. TEST_MOON_VELOCITY_FRAME t = 3332 s: gauge of S02 260 → 204 million km² in played mode (306 with the walls), volumes 460 → 208; S03 relieved at 100 %: no mesh, hidden in both views (threshold 99.5 %). On-screen check to do.
- **Cover and relief side by side, from a single calculation** (the user's choice on proposal, `radar/plan/redundancy.relief_and_cover` and `relief_package`): a single pass over the pairs gives the cover (union of what the other volumes hold, any priority: the figure of the overlap test) and the arbitrated relief; the overlap test (findings, proposed cuts, notes per pair) runs in the same process just after, with the same cached plans, the same instant and the same served shares (`check_ship`, `find_redundancies(resolved=True)`: volumes already in the ship frame); it cost more than 3 min alone, almost nothing this way. The fast estimate returns `cover` and `redundancy`; the preparation reads them (`prep_tab._apply_redundancy`) instead of launching its own test (kept as a fallback if `[tool.redundancy] relief = false`). Line of the list and alert: "SP : 16 % covered by S02, 9 % taken out of its budget" (the relief alert alone no longer appears for a volume that already has this line). TEST_MOON_VELOCITY_FRAME t = 3332 s: cover = test (SP 16, S02 46, S03 100), relief SP 9, S02 46, S03 100. Defect found in passing: `find_redundancies` on already resolved volumes (`velocity` frame) returned an empty list without saying anything (the frames resolved again, without navigation).
- **ESTIMATE badge during the relief**: the relief runs in a process launched by the process of the fast estimate; its counter (`background.RELIEF`) stayed in that process, invisible from the window; each pass of the estimate handed back control within a few seconds with "relief_pending", and the badge went back to grey "ESTIMATE" during the whole relief (7 min on TEST_MOON_VELOCITY_FRAME at 0.5°, seen by the user). The overlap test, which lit the badge from the window, no longer runs there. From now on the window counts the relief from the results received (`cost_estimate._a_done`: in progress as long as an expected result says "relief_pending"), and forgets it if its inputs are replaced (`Tracker.cancel`). Default duration 300 s before the first measurement. Checked off screen (TEST_MOON_VELOCITY_FRAME t = 3332 s, 1°): "overlaps" badge from 0 to 31 %, then inactive at the end of the relief (115 s).

**12 November 2026 (resumption): performance of the global view, meshes (the user's request: the meshes first, the light relief set aside for now)**:
- **Relief on a light plan, measured then set aside**: plan built according to the laws of the cost profiles (one frequency, default mesh, without sky or ground, choice of the waveform at the angles of the table then one range per 1° bracket): TEST_MOON_VELOCITY_FRAME t = 3332 s identical to the exact plan (15.8 s against 84.6 s); t = 0 s (Moon at 763 km) S03 relieved at 100 % instead of 45 % (558 s for the exact one): optimistic near a body (clutter and ground noise ignored), budget underestimated. Lead kept: prudent light plan (no relief where a surface is within range), to be measured.
- **Measurement** (global view, gauge on, TEST_MOON_VELOCITY_FRAME t = 3332 s): meshes of the 4 volumes 5.0 s at 0.5° (VTK filters 3.4 s; 392 000 green triangles for SP, more than 800 000 in total), 1.1 s at 1° (4 times fewer triangles), 0.7 s at 1.5°.
- **(3) Lightened meshes**: the volumes and the gauge of the global view (km) are meshed on a 1° grid (`gui/sim_view.MESH_RES_DEG`, display only; the estimate, the relief and the sphere keep 0.5°). Kept in the code and not in `radar_system.toml`: `cost_profile._stamp`, `calibration._param_stamp` (bytes of the file) and `engine.params_hash` (all the values) change at any modification of the file, even a display one; adding a display setting would invalidate the cost profiles, the recalibrations of the exact calculations and the flight plans (point to review: these fingerprints should ignore `tool.display.`, like `params.fingerprint`).
- **(1) Meshes kept per volume** (`SimView._mesh_key`, `_mesh_cache`, 24 at most): a volume is remeshed only if what it is drawn from changes (volume at the instant with its played relief, scan window, sky, grid; for the gauge: held share, reachable range, relief). A modification or a new estimate remeshes only the affected volumes. During playback, each instant changes the sky: everything is remeshed (the gain there comes from (3)). The sphere was already rebuilt only when it is displayed.
- **"covered by" only for the truncated volume** (the user's request): two volumes that each hold the other's need both displayed "covered by" the other (mathematically exact, illogical for the operator: only one is cut in the played emissions). The line of the list and the alert now appear only for a volume of which the relief takes a share (`prep_tab._shown_finding`), with the relieved share and the volumes that scan it (like the 3D label "handled partially by"): TEST_MOON_VELOCITY_FRAME t = 0 s "SP 9 % covered by S02" instead of "16 %". The overlap test keeps its findings (double-click window, cut or deletion proposed); without relief (`[tool.redundancy] relief = false`), display as before.
- **"show effectively played": sphere holed at the dead cone** (defect seen by the user, TEST_MOON_VELOCITY_FRAME t = 0 s, SP): the red part (dead cone, missing range) stayed drawn, and as a flat disc: the filter of the walls of the relieved edge took any edge inside the shape of the volume, hence, for SP (whole sphere, without its own edge), also the edge of the dead cone, the horizon and the scan limits. Fixed: in played mode the gauge no longer draws any red (`build_range_gauge(played=True)`, global view and sphere; the uncovered area of the sphere hidden too), the green shell stays holed where nothing scans; the wall filter now takes only the points neighbouring the relieved cells (`relief_edge_function`: relieved cells widened by one cell and inside the shape). Measured off screen (1° grid): SP in played mode red 3.01 → 0 million km², green 6.90 → 6.26 (9 % relieved); S02 204, S03 78 (t = 0 s); on-screen check to do.
- **Hole of the dead cone made visible, labels more readable** (the user's requests): in played mode, segments from the ship to the corners of the hole (`geometry.build_hole_edges_km`: outline of the coverage of the faces in the volume, corners by `lateral_edges`, each at the range held by the face that scans it best), drawn with the outline of the volume (same colour, thickness 2); SP at t = 0 s: 4 segments at 800 km. Second line of the held 3D labels: green `#3fbf6a` → `#1e7d45` (unreadable on the green of the gauge).

### Just need of the confirmation and the tracking (12 November 2026, model V6.44.0)

**The user's observation**: the radar cannot reserve resources "as a block" for n potential tracks (`new_targets_per_rr`, `n_targets`) that might never show up, especially when n is large (protection of the ship against a cloud of meteorites). It must allocate the confirmation and the tracking to the just need, and give the rest to the operator's priority. **State found**: the average load of n was reserved everywhere: confirmations at tier P2 (never shed, hard `scheduler._shed`), updates at tier P3, frozen by rule R1 of the margin reuse; the margin given to `realloc_mode` was what remained after this reservation; the Monte Carlo did draw Poisson arrivals, but the freed time went to nobody.

**The user's decisions (questions of 12 November 2026, recommendations retained)**:

| | Question | Decision |
|---|---|---|
| J1 | Order of take-back when an influx exceeds the margin | P5 (reused margin, g brought back towards 1), then P4 (search of the non-self-protection volumes, below its spec, reported); never P1 nor the established tracks |
| J2 | Meaning of `new_targets_per_rr` | **peak to absorb**: verdict on the absorption by this shedding, no reservation, no new parameter |
| J3 | `n_targets` of the brackets | same rule (capacity to check); the saturation rule of 26 October falls under it (beyond the peak) |
| J4 | Return of the unconsumed time | via `realloc_mode` (PRIO_SEARCH, PRIO_TRACK, NONE), under the load ceiling |
| J5 | Arrivals of the Monte Carlo | no real target in nominal; the peak drawn only in the test of the peak |
| J6 | Limit of the shedding of P4 | up to the stop of P4, the stretching reported |

**Model**:
- **Nominal view** (`radar/track/tracking.py`, global key `_targets` = `nominal`, by default): no target present. The false alarms remain confirmed (they arrive whatever happens); no track update or initiation. The plan, the global passes, the confirmation of the rule (R3c), the PRIO_SEARCH margin reuse, the relief and the verdict are computed in this view. The confirmation mode and the Ku frequency remain chosen **at the peak** (the mode must hold the targets when they come); the loads of the peak remain in the report (`faces_peak`, `peak` per bracket).
- **Test of the peak** (`optimizer.peak_absorption`, `allocation.peak_summary`): the same plan assembled in the `peak` view (all the real detections of `new_targets_per_rr` + `objects_per_rr` confirmed, all the tracks of `n_targets` maintained, without margin reuse). The final rule serves the tiers in order: the peak takes back the margin (it is not reused there), then sheds the P4 search (range, then revisit); P1 is served before the targets. **Absorbed** when all the confirmations, initiations and tracks of the peak are served and the confirmation latency at the peak holds. Output `out["peak"]`: state, shed P4 volumes (share of range, tenable revisit), unserved demands, latencies, new alerts at the peak, budgets of the peak.
- **Verdict** (`validation._peak`, "peak" family): NOK for an unserved demand of the peak or an exceeded confirmation latency at the peak; ALERT "shed at the peak" for each P4 volume shed during the peak.
- **Saturation table and PRIO_TRACK**: computed at the peak (tracks in addition to `n_targets`; rate of the present tracks). With no track present, the PRIO_TRACK margin remains free.
- **Monte Carlo** (`montecarlo.run`): the nominal plan, with the budgets of the peak (`optimizer.peak_out`) and the arrivals of the peak.
- **Fast estimate** (live load, time profile on the flight plan): the rule without the tracks (the margin to `realloc_mode`), then the peak with them, without margin (`out["peak"]`); peak not absorbed: NOT_TENABLE. The fast estimate still does not count the confirmation load (the exact calculation counts it).

**Known limits, to resume**: the test of the peak of the exact calculation keeps the P4 search at its plan for the heat, the computing and the scheduler (prudent figures); the fast estimate sees only the tracks of the peak, not its confirmations; the peak is assumed simultaneous on all the volumes (no influx profile over time). Since V6.45.0, the fast estimate counts the confirmation of the false alarms of the nominal view (next section).

### Fast estimate as close as possible to the exact calculation (12 November 2026, model V6.45.0)

**Finding** (`TEST_MOON_VELOCITY_FRAME.json`, t = 0 s; detail in `Working_notes/estimate-vs-exact.md`): the fast estimate said OK (1.5 to 1.7 MW and 11 to 12 % of S time per face), the exact calculation NOK (0.33 to 0.34 MW, 1.7 %; memory bandwidth at 119–149 %). Measured causes: (1) the estimate served all the revisits at 2.71 s through PRIO_SEARCH, because it did not see the memory bandwidth that blocks the margin reuse in the exact calculation; (2) each volume was mispriced at equal revisit (×0.36 to ×4.5): a fixed grid at 1.4 HPBW when the optimiser chooses 1.3 to 2.0, sky noise ignored (+4.15 dB, Moon in the main lobe), lunar clutter ignored (coherent waveforms imposed), and a flaw in the recalibration, which compared the exact plan of a relieved volume with the estimate of the whole volume; (3) no confirmation load. The out-of-date cost table played no part in it (the estimate prices the volumes through their profiles).

**The user's decisions (12 November 2026)**: correct a, b, c, d in that order; b4 option (ii); V1 frequency of the profile = that of the last exact calculation of the volume, otherwise `tool.cost_table.freq_ghz`; V2 recomputation beyond 1° of displacement (body, galactic frame, volume) or 10 % of apparent radius or of Doppler spread; V3 true S time per position; V4 no additional ground factor (the plan contains it).

**Model**:
- **b1, recalibration** (`calibration.measure`): compared with the estimate of the same relieved volume (`out["relief"][id]["code"]` kept by the exact calculation), with the sky of the calculation in the ship frame, and the frequency of the calculation kept per volume.
- **b2–b4, instant profile** (`cost_profile.get_instant`, `[tool.cost_profile]`): the plan of the exact optimiser (`optimizer._best_plan`, same path) for the whole volume at a single frequency, all the grids tried, with the sky of the instant (noise, blinded directions, clutter and the waveforms it imposes). Kept per volume with its geometry (`.instant_profile_cache.json`, 256 at most), recomputed in the background beyond the V2 thresholds; the last one of the volume is used in the meantime (volume "estimating"). The estimate prices each cell at the grid and the frequency of the plan (energy and S time per position of its 1° slice, an empty slice taking the nearest one through the scan-off factor, E ∝ h⁻⁴), the blinded directions removed slice by slice.
- **c, resources that stop the margin reuse**: per position, memory traffic and computing energy from `compute.look_cost` (same rule as the exact budget); the same fills (`margin._fill`) as the exact reuse bound the revisit gain of each volume before the rule; beyond 100 % at the requested revisits: NOT_TENABLE (the NOK of the exact calculation).
- **d, confirmation and calibration**: the confirmation of the false alarms of the nominal view (`tracking.sector_budget` on the plan of the profile, reference Ku frequency, imposed or admissible mode of least load), a P2 demand per face; the S and Ku calibration time of each face (`array_errors`) in the permanent consumption.

**Measurements** (T1 and T3, `tools/estimate_compare.py`, `tools/exact_compare.py` with `--workers 2 --cap-gb 7` and resumption per volume): energy per face −12 % / +6 % raw, −5 % / +6 % recalibrated; S time ±8 % recalibrated; Ku time +4 %; revisits 30 s and NOT_TENABLE like the exact calculation (memory 121 % against 119–149 %). Per volume, exact / estimate at equal request: SP 1.00–1.10, S01 0.97–1.05, S02 0.97–1.00, S03 0.79–1.36. **Leftovers**: the distribution of S03 (the most cut by the lunar clutter) and that of the memory bandwidth between faces; reference Ku frequency for the confirmation; simultaneous beams, buffers and heat not estimated (peaks, not loads proportional to the rate); global couplings (eclipse) absent; 14 GB of RAM in the estimate's process during the relief; first profile of SP taking several minutes.

### Revisit required in every direction (13 November 2026, model V6.46.0)

**Finding** (N3 of the evening of 12 November): in `mission_example`, S01 (5 000 km, revisit 20 s) became entirely relieved by S03 (8 000 km, revisit 120 s): the cover only judged the cumulative criterion at the range of B (step 2.3, looks spaced by v × RR of A), the revisit of B not being a requirement in itself. **The user's decision**: the revisit of a volume is also a requirement to revisit each direction every x seconds (a target can appear inside the volume: unmasking at the limb, launch).

**Model** (`redundancy.need_met`): A only meets the need of B if its revisit (requested, or held if slower) is at most that of B, **and** it reaches the range of B on the target of B with the cumulative criterion; otherwise reason `REASON_REVISIT`. All the cover calculations go through this test: relief of the exact calculation (`optimizer.run`), relief of the fast estimate (live view and "effectively played" view, `relief_cached`), cover test of the interface (`find_redundancies`), redundancies of a finished calculation (`in_plan`, verdict 5.3). Test `test_a_slower_revisit_never_meets_the_need`. The compensation "extra range makes up for a slower revisit" in the module's documentation is removed.

### Memory bandwidth, redundancies on the cut volume, cache stamps (13 November 2026, model V6.47.0)

**Memory bandwidth**: `compute.memory_bw_tbps` goes from 50 to **200 TB/s** (the user, working value to be refined). At 50 TB/s, `TEST_MOON_VELOCITY_FRAME` was NOK (119–149 % per face in exact, 121 % in estimate); expected at 200 TB/s: 30–37 %. In the test cases, the bandwidth bounded the PRIO_SEARCH margin reuse of `mission_environment` (F1), `mission_example` (F1–F4) and `mission_example_csv` (F1): the margin now goes to the next resource (energy, ship energy, S time, floor `rr_min_s`).

**Redundancies limited to the cut volume** (point (a) of 12 November, the user's agreement): with `tool.redundancy.relief = true`, the proposals of the double-click in the mission preparation and the redundancies of a finished calculation (`in_plan`, `verdict.redundancy`) no longer bear on the union of the volumes that meet the need but on the part that the relief actually removes: only the relieved volumes; part = that of the relief; "by" = the volumes that relieve; deletion proposed only if the relief takes `cover_full` of the volume; cut by the boxes of only those relieving volumes whose relief takes the cover (`cover_full` of that volume), never a part that the volume still searches (`find_redundancies(cut=)`, `check_ship(rl=)`, `in_plan(relieved=)`). The per-pair notes remain on all the pairs; `relief = false` unchanged. The `redundancy` block of the test cases (test bench, without relief) is unchanged.

**Cache stamps** (point (c) of 12 November): cost profiles, recalibrations, time profiles and flight plans are stamped by `infra.params.values_stamp`, a fingerprint of the **values** of the parameter file excluding `meta.`, `tool.cli.` and `tool.display.` (before: the bytes of the file, so a comment or a colour invalidated everything). Checked on copies of the file: comment, `source` text and display value without effect, physical value taken into account.

**N3** (13 November 2026, 59.1 min): differences consistent with the impact list written before the calculation (bandwidth ÷4 everywhere; margin reuse: `mission_example` S01 and S02 at the 1 s floor, S03 28.5 → 3.6 s, `mission_example_csv` S01 1.96 → 1 s, `mission_environment` E_EARTH 65.6 → 26.3 s and E_JAMMED 32.8 → 13.1 s; `verdict.redundancy` receives the relieved volumes; no verdict state changed); an unforeseen drift of 10⁻⁹ to 10⁻⁵ relative on `mission_target_library` (scheduler, T_SHIP), without effect on the states, refrozen with the user's agreement; snapshots refrozen (`tests/snapshots/JOURNAL.md`). **End of the M5 pass of 5.4.**

**"effectively played" view** (13 November 2026, checked against the plans at the user's request): the blind range drawn is the true one, c (pulse + limiter overlap) / 2 of the waveform of each slice (TEST_MOON_BASIC: SP 3–15 km, S01 300 km, S02 30–120 km, S03 3–30 km), small at the scale of the volumes; the default view starts from the minimum range of interest. Only the first blind zone (around the ship) is drawn: the eclipses of an ambiguous train (at each PRI) remain an average loss.

### Appearing target: limb watch and unmasking (13 November 2026, model V6.49.0)

**Finding**: the detection criterion of step 2.3 assumes a target that approaches from beyond the range (cumulative looks spaced by v × revisit); a target that appears above the limb, or that unmasks, appears at a given range and stays there; with a zero closing speed the model fell back to "a single look", far too severe (point deferred from 11 November).

**The user's decisions** (13 November 2026): target altitude h_t = mission parameter (different according to the body); elevation band computed from h_t and the distance to the body; the whole visible limb in azimuth; criterion cumulative Pd X (that of the volume's search) within a delay T after the emergence, T = 30 s by default ("at least 30 s"); rising speed = ship orbit + the target's own speed (average of its class, editable) in the most unfavourable direction; body mask and limb clutter of step 2.5; the criterion replaces the entered range and revisit (a), recomputed at each instant (b); general criterion "the target appears" valid in any frame (iii), N looks chosen at least cost, N at most 10 (ii).

**Model**:
- **Criterion "N looks at the same range"** (`detection.required_snr_db(n_looks)`, `radar_model.solve_look`, driver `Detect-POP<N>`): independent looks, each at 1 − (1 − X)^(1/N), same law of positions and fluctuation as the cumulative criterion.
- **Choice of N** (`radar_model.popup_looks`): N from 1 to `tool.detection.popup_looks_max` (10) minimising N × SNR_required(N) (search load ∝ looks per second × energy of one look), on the curve of one sample of the target's fluctuation at `detection.pfa`; revisit = T_eff / N; the plan then reaches the criterion exactly with its waveforms. Example: SW1 → 3 looks in 30 s, RV → 4 looks (revisit 7.5 s), SW0 → 1 look.
- **Volume**: key `popup` (any frame) and `popup_delay_s` (default `tool.mission_defaults.popup_delay_s` 30 s); limb watch in the limb frame: `limb_watch`, `limb_h_min_km`, `limb_h_max_km`. `frames.popup_resolve` (in the resolution of the frames, at the navigation instant) replaces `rr_target_s`, and for the limb `range_km` (farthest emergence: grazing ray at h_min, target at h_max beyond the tangent point), the band `eps` (0 → depression(h_min) − depression(h_max)) and `limb_alt_km` (= h_min); T_eff = min(T, shortest dwell time in the band, computed in plane geometry: horizontal speed of the ship / |r| + v_close_max of the target / (R + h)).
- **Mission preparation**: boxes "limb watch" (Limb group, minimum and maximum altitudes) and "the target appears", detection delay; the computed values are displayed under the delay, the fields they replace are greyed out.
- Measurement on TEST_MOON_BASIC (t = 0, Moon, 763 km, RV 5 km/s, 0–200 km): band 0 → 6.78°, range 2 655 km, 97 s in the band (498 s for a stationary target), 4 looks in 30 s; plan: 51.6 J per position (grid 1.5) against 31.7 J (grid 2.0) with the approach criterion on the same box.

**Leftovers**: the Monte-Carlo (5.4) still draws approaching targets for a "popup" volume; the cover test (`redundancy.need_met`) judges the coverage of a "popup" volume with the approach criterion; the target's own speed is counted as horizontal (a vertical climb is not added).

### Tracks of the fast estimate brought to the model of 3.3 (13 November 2026, model V6.50.0, step 5.5, point D)

**Review of the fast estimate's deferrals** (checked in the code on 13 November 2026): since V6.45 the search is no longer priced by the cost table but by the volume profile (`cost_profile.compute`, laws of the optimiser) and the instant profile (exact plan `optimizer._best_plan` with the sky of the instant). Deferrals **1.5** (sky noise, blinding), **2.3** (cumulative Pd, Pfa derived from the false alarm budget, confirmation of the false alarms) and **2.4** (class and Swerling through `sector_target`): **covered**; the only reservation, the table (cold sky, one look, GENERIC SW1) serves as a provisional value while a profile is being computed (estimate badge). Deferral **3.3**: **not covered** until now, the tracks kept the old Ku pointing (known acceleration, without pointing law, without initiation or loss).

**Measurement of the gap** (frozen snapshots, peak view, test values, not performance):

| Mission / volume | Targets | Fast | Exact | Gap |
|---|---|---|---|---|
| sky_demo / MOON | 2 | 5.8 W | 85 W | ×15 |
| synthetic_mix / KV | 8 | 44 W | 6.8 kW | ×156 (Ku time ×220) |
| target_library / T_DECOY | 2 | 56 W | 12.5 kW | ×223 |

The gap comes mainly from the re-initiation of the lost tracks (T_DECOY: 23 W of updates, 12.5 kW of initiations at 1.9·10⁵ J, loss 3.3 % per update; KV/1: 0.9 kW and 5.9 kW, loss 4 %), then from the cost of the updates (pointing law, grouped updates). The exact track budget (`tracking.budget`) takes 28 to 99 s per mission: too long at each modification, good to keep in cache per volume.

**The user's decisions** (13 November 2026): option (a), track profile per volume attached to the instant profile (and not a recalibration on the last exact calculation); Q1 the slices in the key of the instant profile (a modification of a slice recomputes it); Q2 reference Ku frequency (`tracking.KU_REF_GHZ`, like the instant confirmation), not all the candidates; Q3 the old pointing while waiting for the profile; Q4 a volume relieved in full receives its instant profile over its whole volume for its tracks; Q5 a test.

**Model**:
- The instant profile (`INSTANT_FORMAT` 5) keeps the tracks that its exact budget (`tracking.sector_budget`, already called for the confirmation) already priced: per slice, at the peak, per face `e` (share of the face's electrical power), `tk` (Ku time), `q_w` (heat), and for the diagnostic `p_loss_per_update`, `initiations_per_s`, `init_energy_J`, `init_time_s`, `energy_per_update_J`, `unreachable_tracks` (`cost_profile._instant_budget`, which replaces `_instant_confirmation`). Time cost: nothing extra.
- `tracking` is no longer a display key of the instant profile (`_IDISPLAY`).
- `cost_estimate.add_tracks`: the "tracks" demand (peak view, unchanged in the just-need allocation) takes these values (W drawn = e × power of the face / efficiency of the chain); `live_allocation` gives `tracks_priced`.
- Exact calculation unchanged, snapshots unchanged (their `fast_estimate` does not read the instant profiles). The change of format recomputes all the instant profiles once.

**Check** (synthetic_mix / KV): at the Ku frequency of the exact calculation (14.2 GHz) the tracks of the profile equal the exact calculation to 10⁻¹⁵; at the reference frequency (14.0 GHz) KV/0 −0.2 %, KV/1 +15 % (the exact calculation chooses its Ku frequency at least cost); "tracks" demand of the fast estimate: 46 W → 8.3 kW drawn. Test `test_instant_profile_prices_the_tracks_by_the_step_3_3_model`; 7 targeted tests passed.

**Leftovers**: the fast estimate of the tracks is pessimistic by 0 to ~15 % because it does not choose the Ku frequency; the cost of an initiation (1.9·10⁵ J on T_DECOY) is high and deserves a separate look (model of 3.3: local search, frequency hops).

### Diagnosis per constraint in the mission preparation (13 November 2026, step 5.5, point A)

**Finding**: the Results tab has its diagnosis (verdict per constraint, quantified advice, "Verify", step 5.3), but only after an exact calculation of several minutes; in the mission preparation, the fast estimate computed the resources that block (`binding`) without saying why or who weighs.

**The user's decisions** (13 November 2026): Q1 a "Diagnosis" panel under the load bars, next to the 3D view; Q2 the five resources of the fast estimate (energy, S time, Ku time, memory bandwidth, computing), one line refers to the exact calculation for heat, beams, storage and links; Q3 all the lines, the constraints in alert or failure first, collapsible per face; Q4 estimated levers displayed, "to be checked by Calculate" (Verify stays in Results); Q5 nominal view and peak view side by side; Q6 the same grouping per constraint in the Results tab, in a separate pass (to be done).

**Model** (`radar/estimate/diagnosis.live`, no physics: reading of the result of `cost_estimate.live_allocation`, which now keeps the full report of the peak `peak.report` and the share of each volume in the memory bandwidth and computing `other_loads.shares`):
- **States**: energy, S time, Ku time: ALERT when the rule holds a demand below its demand on a constraint at the load ceiling (only those hold back: the rule fills each constraint up to the ceiling), NOK when the held demand is never shed (P0 to P2); memory bandwidth and computing (at the requested revisits): OK up to the ceiling, ALERT up to 1, NOK beyond.
- **Who weighs**: the share of each demand (search, confirmation, tracks, permanent operation) in the constraint, with its served level.
- **Levers**: deficit = what the held demands do not obtain (or the load beyond the ceiling); an element of share a > deficit relieves it alone by keeping f = 1 − deficit / a of its load, through the laws of the rule: search R' = R·f^¼, below ρ_min the revisit lengthens (`allocation.search_effect`), or RR' = RR / f; tracks n' = n·f or period T / f; no single one: a common factor on all the searches and tracks of the constraint; memory bandwidth and computing: revisit only.
- **Volumes**: range held / requested, served revisit, constraints that limit it, part out of range, shedding at the peak, confirmation impossible.
- **Interface** (`ui/suite/diagnosis_panel.py`, `SceneView(diagnosis=True)` in the mission preparation only): "Volumes" branch, one branch per face and one for the ship; Nominal and Peak columns; a click on a line that names a volume selects it. Its height is adjusted with the mouse (the user's request of 13 November 2026, like the width of the left column): splitter between the 3D view (with its playback bar) and the information part at the bottom (live load, calculation status badge, panel), 230 px at start; collapsed, the panel keeps only its status line and the 3D view takes the rest. The 3D view keeps its zoom when it is resized (splitter or left column): the view angle (the scale in parallel projection) follows the height of the view, the pixels per unit remain (`view3d.keep_scale_on_resize`, also in the scenario editor).

**Check**: case of a capped volume (two volumes, faces capped below their need) checked off screen; test `test_diagnosis_of_the_live_estimate`; interface tests (import, main window) passed. No model change (MODEL_VERSION unchanged), no snapshot touched.

**Q6, Results tab** (the user's decisions of 13 November 2026, Q6a-Q6d): the Verdict table becomes a tree read like the Diagnosis panel (`validation.verdict_tree`, `validation.owner_sector`): Volumes branch (one node per volume, its search, confirmation, track, peak and ship lines that name it), one branch per face, a Ship branch (ship, navigation pointing, in-flight passage); all the constraints (Q6a), the worst first, the OK branches collapsed; columns kept except "object", which has become the branch (Q6b); each piece of advice under its constraint, the Advice table removed, "Verify" acts on the advice selected in the tree (Q6c); a click on a line of a volume selects it in the per-sector table (Q6d). Test `test_verdict_grouped_by_constraint` (target_library: 124 constraints, 35 pieces of advice, all placed).

**Results tab, revisit and loads** (the user's questions of 13 November 2026 on TEST_MOON_VELOCITY_FRAME: "RR 30 s everywhere in exact whereas the estimate gives 12.9 s", "loads per face identical to the estimate"): the exact calculation did perform the reallocation (PRIO_SEARCH, `margin_reuse`), but the 3D label displayed the requested revisit (`rr_est_mission_s`, rule R5: the verdict stays at the requested revisit); the load bar of the Results tab was the live fast estimate of the mission (ESTIMATE badge), not the exact calculation. Decisions (P1, P2 a): the label displays the real revisit of the reallocation (`rr_real_s`), the verdict stays at the requested revisit; the bar of the Results tab displays the loads of the exact calculation (`SceneView.set_exact_load`: drawn power and permanent operation through the real `power_allocation` of the reallocation, S and Ku time through `margin_reuse.faces.resources_real`, otherwise the totals of the budget; EXACT badge, verdict state). Saving: the last exact calculation is written into the working file (`results` section) on saving and reopened without recomputation, marked out of date if the mission has changed.

**Pause of the estimate during an exact calculation** (the user's rule of 13 November 2026: "when an exact calculation is requested, pause the approximate calculation for the current instant"): `background.pause_estimate` suspends (psutil) the processes of the fast estimate — live estimate, cost and instant profiles, relief, redundancy check, with the processes they have launched — and `live_allocation_async` no longer launches anything (last result given); resumption at the end of the exact calculation, whether it succeeds, fails or is cancelled (`MainWindow._resume_estimate`, the view requests the estimate again), and on exiting the application; badge "ESTIMATE PAUSED - EXACT RUNNING". The calculation in progress resumes where it was. Checked: 0.00 s of CPU for the process during the pause, normal resumption.

### Timelines (13 November 2026, step 5.5, point B)

**Finding**: the scheduler (4.3) builds for each face and band a synthetic timeline (search pointings in scan order, updates, drawn confirmations and initiations, calibration, priorities without preemption, recharge pauses) but kept only figures from it; nothing could be displayed.

**The user's decisions** (13 November 2026, B1-B6): the synthetic timeline of the scheduler replayed on demand from the exact result (not that of the Monte-Carlo; nothing stored in the result); a "Timeline" button in the Results tab opens a window, a double-click on a face of the verdict opens it on that face; horizon of the scheduler (the longest search revisit of the face, capped), initial view `tool.display.timeline_view_s` (1 s), wheel to zoom, drag to scroll; colours by priority (P0 calibration, P1 self-protection, P2 confirmation and initiation, P3 updates and burn-through, P4 one hue per volume), hatched pauses, late updates underlined in red; transmission time only (the model does not know the listening windows), stated in the window; summary per face and band (load per priority, longest wait per task, dispersion of the revisit, stretches, pauses).

**Model**: `scheduler.schedule(record=True)` keeps the transmissions of each face and band (start, duration, task, nature, priority, release date, delay) and the pauses; `scheduler.replay` replays the whole scheduling (same classes, same sequence of draws) on `scheduler.mission_for_replay` (resolved frames, spectrum exclusions, relief codes of the result); ordinary outputs unchanged (no snapshot touched). Checked: the replay gives back the stored figures of the scheduler on the 9 test missions (1 to 14 s); window `ui/suite/timeline_window.py` checked off screen. Test `test_scheduler_timeline_replayed_as_built`. Duration measured on TEST_MOON_VELOCITY_FRAME: 92 s, of which 90 s to redo the sky and the Moon clutter of each volume (`optimizer.sector_sky`, whose blinded directions the scan order needs; cached during the exact calculation, redone from cold): the replay runs in a separate process (fluid window, duration message) and stays in memory for the session (immediate reopening). "Whole horizon" button: the whole horizon at once (initial view 1 s). Tooltip (the user's request of 13 November 2026): for each search transmission, the scan-off angles on the two axes of the face, az = asin(u) (horizontal axis of the face) and el = asin(v) (vertical axis), and the total scan-off, for each pointing of the burst (`scanorder.sector_scan` keeps `dwell_uv`, the scheduler carries it up to the recorded transmission; stored outputs unchanged); the tasks that the scheduler draws statistically (confirmation, tracks) have no direction in the model, nor does the calibration: the tooltip says so.

**Verdict with the reallocation** (the user's question of 13 November 2026: "why does the verdict announce only 1.128 MW for ship energy whereas the reallocation is active?"; then "do that for all the variables considered, including the %"): the verdict is still judged at the requested revisit (R5, unchanged); the state actually played with the reallocation (assembly at the real revisits, already built by `margin.reuse` then thrown away) is kept for the duration of the verdict (`margin_reuse._real`, removed from the result) and its constraint table computed (`validation.constraint_rows`): each line of the verdict receives `with_reuse` {value, unit, load, state} and the verdict a `with_reuse` summary (factor and real revisit per volume, what bounds them, the most loaded resource then). Results tab: columns "load % (reuse)" and "value (reuse)", a "Margin reuse" line in the header; an older result says so ("need a new calculation"). Checked on mission_example_csv: 87 lines out of 90 (the peak lines have no equivalent), lines at the requested revisit unchanged. Limit: the "reuse" range is that of the plan (the cumulative range at the real revisit is in `margin_reuse.sectors.range_km_at_rr_real`). The snapshots change (new keys): N3 and refreeze to be done.

### Mission report (13 November 2026, step 5.5, point C)

**The user's decisions** (13 November 2026, C1-C6): a self-contained HTML page (opens anywhere, prints to PDF from the browser, no dependency, no external link); content in order: identity (file, model version, instant t and UTC, navigation, date of the calculation, up to date or out of date), verdict (state, limiting resource, reallocation, target peak), constraints in alert or failure with their advice and checks, all the constraints per branch (Volumes, F1-F4, Ship) with the "reuse" columns, per volume (ranges, revisits requested / in mission / with reallocation, waveforms, faces, confirmation, tracks, alerts), per face (drawn power at the requested revisits and with reallocation, permanent, S and Ku time), redundancies and overlaps, Monte-Carlo if it has been run, alerts of the calculation; the 3D view as displayed (embedded PNG); the profile along the flight plan if it exists (availability per volume, events); English like the interface; traceability: model version, fingerprint and stamp of the parameter file, count of V / D / ?, and as a checkable option the annex of all the parameters (value, unit, status, source, date).

**Code**: `infra/report.build_html` (no physics, everything is read from the result), File › Export › "Mission report (HTML)..." menu of the Results tab (`ResultsTab.export_report`, context through `MainWindow._report_context`). Test `test_mission_report_page`. Size: ~50 kB on TEST_MOON_VELOCITY_FRAME without image, ~260 kB on target_library with the annex of the parameters.

### Shared selection in the mission tool (13 November 2026, step 5.5, point E1)

**The user's decisions** (13 November 2026, Q1-Q5, the rule of the scenario editor of 8 November "a click on an element selects it in all the lists where it appears"): Q1 the volumes and the faces; Q2 a click on a volume in the 3D view (its label or its surface) selects it everywhere in the tab, and the reverse highlights it in the view; Q3 a single selection for the whole window (mission preparation, Results, Profile); Q4 a click on a face zone or on the load column of a face selects it (face branch of the Diagnosis and of the verdict, lines of the face in the open Timeline); Q5 rendering: thick outline, label framed in white, the others unchanged.

**Code**: `gui/selection.Selection` (kind "sector" or "face", identifier; same selection: nothing is emitted, hence no loop), created by the main window and connected by `attach_selection` in the mission preparation (3D view, list of sectors, Diagnosis panel, load columns), the Results (3D view, verdict tree, per-sector table, Timeline window) and the Profile (availability table, timeline: lines in bold); 3D view: `SceneView._pick_volume_or_face` (the label first, then the nearest object along the ray: a volume in front of a face zone wins), `show_selection` (outline at `SELECTED_LINE_W` 5 px, zone outline in the colour of the face, framed load column, `LineLabels.set_selected`), kept at each rebuild. Test `test_shared_selection`. Limit: the global view (global mode) does not yet take the selection clicks of the volumes.

### Memory of the estimate (14 November 2026, step 5.5, point E2)

**Finding**: the user had seen an estimate process rise to 14 GB on TEST_MOON_VELOCITY_FRAME. **Decisions**: R1 measure first; R2 machines of 32 to 64 GB: target ≤ 8 GB for the estimate, all processes combined (a quarter of the smallest machine, the exact calculation keeps its room).

**Measurements** (TEST_MOON_VELOCITY_FRAME, empty caches):

| Measurement | Before | After |
|---|---|---|
| One instant (t = 3774 s), application configuration | 4.38 GB, 6 processes, 217 s | 3.66 GB, 3 processes, 192 s (grouping) |
| 10 instants of the flight plan, t = 2 000 to 18 000 s | 2.9 to 4.8 GB per instant, no accumulation (the memory goes back down between the instants) | — |
| t = 0, application configuration | **20.4 GB**, 536 s | **4.08 GB**, 539 s (blocks) |
| Instant profile of SP alone at t = 0 | 22.7 GB | 2.9 GB |

**Causes and remedies**:
- the jobs of the estimate ran in 5 processes (estimate of the instant, and within it the cost profiles, the instant profiles and the relief, plus the redundancy check), each with its caches of the sky, the masks and the plans: in a worker process, the nested jobs now run in threads of that process (`background.job_executor`, one thread per kind) and the redundancy check goes to the estimate's process (`cost_estimate.estimate_pool`); gain 16 %;
- **main cause**: the surface clutter (`environment.clutter_over_signal`) formed a matrix of directions × points of the iso-range ring and about ten arrays of that size: for SP (the whole sphere) at t = 0, with the Moon seen large from one face, several GB each; the directions are now processed in blocks of `CLUTTER_BLOCK_ELEMS` (2·10⁶ elements, ~16 MB per array): same sums, bit for bit (test `test_clutter_by_blocks_is_the_same_sum`).

**Leftover**: the duration at t = 0 (about 9 min for the complete estimate, 2 min for the instant profile of SP) has not changed; to be looked at with the performance risks.

### Step 5.7, point R0: robustness of the model to its parameters, N4 battery (14 November 2026)

**The user's requirement** (repeated since the beginning, recalled on 14 November 2026 at the opening of 5.7): the model must follow a change of its parameters without the physics collapsing or code having to be rewritten; example: slightly larger arrays in the final design (more TRSAs, more TRMs per TRSA, larger aperture). **Decisions**: R0-Q1 test cases: one more ring of TRSAs, one fewer, more Ku TRMs per TRSA, more Ku and S TRMs per TRSA (same TRSA size); R0-Q2 the geometry of the ship and the placement of the antennas are fixed, the centre of each array stays at the same place, only the surface and the shape of the array change; R0-Q3 4 faces: 4 additional small faces will cover the dead cone, neither designed nor implemented, for V7 (the open point "number of faces hard-coded" is deferred there); R0-Q4 a separate battery, **N4**, run only on request.

**Code**: `tests/test_flexibility.py` (marker `n4`, excluded from any other pass by `tests/conftest.py` except with `RADAR_N4=1`), `python tests/run_tests.py N4`; each variant is a copy of the parameter file modified by `infra/params_edit` (the operator's editing path), launched in its own process (`RADAR_PARAMS`) with its own fast estimate table (`RADAR_COST_TABLE`, new: never the repository's one; `cost_estimate.DEFAULT_TABLE_PATH` and `tools/gen_cost_table.py`), and compared with the default file: numbers of TRSAs and TRMs, surface and peak power drawn from the file; boresight gain = 10 log of the surface ratio (to 0.5 dB); range of a fixed waveform in the right direction; the whole chain (optimiser, tracks, scheduler, computing, allocation, verdict on mission_example.csv; estimate table built and live allocation); requested energy in the right direction. **First N4 run (14 November 2026)**: **4 variants out of 4 passed** in 29.2 min (variants one after the other: in parallel, with each estimate table opening one process per core, 58 processes were running at once; the reference only once, with the repository's table). The first attempt showed that the power drawn by the ship on a test mission rises when the array grows: this is correct, the permanent operation (receive chains and ADCs of each TRM, about 71 kW per face) follows the number of TRMs (0.284 MW × 240 / 196 ≈ 0.348 MW measured); the test therefore checks separately the permanent part (follows the number of TRMs) and the tasks (follow the surface). Audit: the numbers of TRSAs and TRMs, the surface, the peak power and the array errors derive from `[aperture]` (`radar_model`, l. 923-940); the caches of the pattern and of the structure are written only for the default file.

**No estimate without a scenario** (the user's rule of 13 November 2026: "do not launch an approx calculation as long as a scenario is not loaded"): in the mission preparation, the live load, the gauge, the volumes of the global view, the range alerts and the redundancy check wait for a linked scenario (the flight plan that gives the navigation and the sky): `SceneView.estimate_allowed` (passed to the global view), `PrepTab._update_alerts` and `_start_redundancy_check`; badge "NO SCENARIO - NO ESTIMATE"; loading the scenario relaunches the mission preparation (`_apply_scenario_t`), hence the estimate.

**Leftovers**: on-screen check of the Results tab and of the Timeline window by the user.

### Step 5.7, points A1 to A4: triage of block A (19 November 2026, model V6.50.1)

**A1 degraded modes, A2 TRM failures over the course of the mission, A3 thermal couplings**: **deferred to V7** (the user's decision of 19 November 2026: they are not part of the MVP). The framing proposed for A1 (not validated) is kept as a record in `Roadmap.md`, step 5.7.

**A4 cost of an in-flight waveform reselection** (deferral from step 4.4, point E1): `compute.reselect_ops_per_entry` goes from 10³ op (D) to **10⁴ op (V)** (the user's choice 1a): re-evaluating an entry (plan, group of scan-off bins) amounts to weighting the measured spectrum (about 1 000 bins) by the filter response of each candidate frequency, at 8 op per complex multiplication, i.e. about 8·10³ op. The value remains **reported only**, outside the computing load and the verdict (choice 2a): at worst 45 groups of entries on the test missions, hence 4.5·10⁵ op per reselection; even at 100 reselections per second, at least seven orders of magnitude below the load of a face (10¹¹ to 10¹⁴ op/s) and ten below its capacity (4·10¹⁸ op/s). Effect: only the `reselect_ops` key of the outputs is multiplied by 10; the frozen values that carry it (the 9 test missions) will differ at the next N3, no load and no verdict changes. As the cache stamp follows the values of the parameters, recalibrations, profiles and flight plans are recomputed once.

### Step 5.7, block B: triage of the open points, B9 and B11 (19 November 2026, model V6.51.0)

**Triage validated by the user** (detail per point in the table of open points of `Roadmap.md`): done or settled B1 to B7 (confirmation and eclipse, initiation, zones of responsibility in the mission preparation, displayed geometry, number of faces in V7, RCS variability, revision of the slab); **before the freeze of the RF model**: B8 hop decorrelation of targets with a dominant scatterer, B9 false alarms, B10 ties of the optimiser, B11 `pulse_scale`; deferred: B12 and B13 to phase 6, B14, B16 to B19 and B21 to V7, B15 to V7, B20 and B22 abandoned; `rx_taper_edge` to block E.

**B9**: the per-cell Pfa of the search (`radar_model.search_pfa`) is rounded **down** to 1/20 of a decade (`detection.quantise_pfa`, `floor`, a Pfa already on the grid being kept), and no longer to the nearest: the analytical false alarms of a sector stay at `fa_per_rr` at most (10.1 to 10.6 per revisit for 10 tolerated before). Cost: at most one step of 12 % of Pfa, less than 0.02 dB of requested SNR. Expected effect: search energies and times very slightly up on the sectors whose Pfa was rounded up, hence small but numerous differences in the frozen values at the next N3; test `test_physics` (false alarms of S02 of `mission_example`) tightened: between `fa_per_rr` / 1.13 and `fa_per_rr` + 0.05.

**B11**: `wf_by_bin[].pulse_scale` is output at full precision (rounded to 3 decimals before); `scanorder` reads it for the time of a dwell, so the scan times change by 10⁻³ at most.

**B10** (19 November 2026): **already handled** since step 3.1 (E6), an out-of-date open point: each cost comparison of the optimiser goes through `snap` (relative rounding to `tool.optimizer.tie_rel_tol`, 10⁻⁹: segments, dynamic programming, choice of the plan, ranking of the frequencies by `rank_key`); on a tie the first candidate of the search space (the simplest) wins, then the secondary criteria of `rank_key` (energy, time, distinct waveforms, default spacing, most central frequency); identical candidates (single pulse COHERENT or NONCOHERENT) are removed by `prune_dominated`, the first one kept. The choice is therefore deterministic; there remains only the case, with a probability of the order of 10⁻⁷ per comparison, of two values equal to within rounding placed on either side of a `snap` boundary; laptop / desktop difference measured on the frozen cases: at most 5.7·10⁻¹¹ (27 October 2026). No code.

### Step 5.7, B8: hop decorrelation of a target with a dominant scatterer, pass 1 (19 November 2026, model V6.52.0)

**Finding**: only the RV is SW3/4 in the library; frequency hopping counted each spacing of c / 2L (L = `length_m` = 1.5 m, 100 MHz) as an independent draw of the whole fluctuation, the shape going from 2 to 2 × draws. Measurement (analytical calculation, 0.2 s): on a pointing of n = d samples, the requested SNR rises with β = 0.5 by +1.6 to +2.2 dB at Pd 0.9 (Pfa 10⁻⁸), by +3.3 to +4.4 dB at Pd 0.99, by +4.8 to +6.3 dB at Pd 0.999 (Pfa 10⁻⁶), for n from 4 to 16; the search benefits less (decorrelation through T₀ between revisits), the confirmation and the initiation (Ku pointings in a few ms, Ku T₀ 0.4 s) almost entirely.

**Views of two RV models** (provided by the user; dimensions estimated on the images, orders of magnitude): American model (≈ 2.0 × 0.55 m): from the front, sunshade of the seeker with the mirror at the bottom (≈ 0.30 m, consistent with `optics_diameter_m`), four flat tank ends (≈ 0.18 m), front plate (≈ 0.38 m), two cylinders, edges: several comparable specular scatterers; European model (≈ 1.6 m alone, 2.4 m with booster, ≈ 0.41 m in diameter): deep sunshade, mirror (≈ 0.24 m) and central obscuration (≈ 0.11 m), few flat surfaces from the front: the mirror dominates. **The user's decision**: the RV is a sum of scatterers of which the most important is a priori the mirror; SW3/4 kept (source of `fluctuation` corrected).

**Model (the user's decisions 1a, 2, 3)**: (1) the frequency decorrelation follows the **radial** extent of the scatterers seen: `Target.decorr_length_m` = `frontal_depth_m` for a class seen from the front (`aspect_policy` frontal) that gives it, otherwise `length_m`; RV 0.3 m (D), i.e. c / 2L = 500 MHz; used by `frequency_draws`, the agile S variants (`optimizer.agility_for`) and Ku variants (`tracking._ku_candidates`), the hop frequencies of the initiation (`tracking.init_hop_freqs`, Monte-Carlo included); (2) a share β = `fluct_fixed_var_frac` (RV 0.5, D; 0 by default, the other classes unchanged) of the variance of the fluctuation follows the aspect only (decorrelated by time, not by frequency): shape of a pointing `radar_model.hop_shape` k = 1 / (β / (k₁ m_t) + (1 − β) / (k₁ m_f)), m_t = min(n, 1 + T_obs / T₀), m_f = min(n, m_t × draws) (moment matching; β = 0 gives back k₁ m_f, β = 1 gives k₁ m_t); the Monte-Carlo draws the pointings with the same shape. On an RV pointing of 8 samples: shape 14 → 2.7 in S (600 MHz of agility, draws 7 → 2) and 16 → 3.4 in Ku (2 GHz, 21 → 5). Test `test_hop_decorrelation_of_a_dominant_scatterer`.

**Leftover (pass 2, before the freeze)**: between pointings on different frequencies (confirmation attempts K1, initiation hops H1), the share β is common and the pointings are no longer independent; the analytical calculation (H2) and the Monte-Carlo (one power draw per frequency) still assume them to be independent (optimistic). Recalibration of β and of the frontal depth, and frontal RCS of the body (open point), by a physical optics calculation on the 3D models when the user has the files. Expected effect at the next N3: missions that carry an RV (energies, revisits, confirmation and initiation, verdicts possibly downgraded), frozen values to refreeze.

### Step 5.7, B8: pass 2, share of the power common to the frequencies (19 November 2026, model V6.53.0)

**The user's decisions**: (1) additive Gamma model; (2) the S echo that triggers the confirmation remains independent of the Ku pointings (prudent: an S detection would select the strong A values; to be reviewed at the physical optics recalibration); (3) 12 nodes (`[tool.detection] common_nodes`).

**Model** (`radar_model.common_part`, `b_shape`): power of a pointing G = β A + B, A ~ Gamma(k_a) of mean 1, k_a = β k₁ × polarisation diversity (one time sample: the pointings are short compared with T₀), **common to all the frequencies** and to all the pointings of the target within T₀; B = (1 − β) B', B' ~ Gamma(k_b) drawn per frequency, k_b such that β² / k_a + (1 − β)² / k_b = 1 / k_pointing: the law of each pointing keeps the shape of pass 1, only the correlation between pointings changes. β = 0: no common part, calculation path unchanged (identical to the bit, snapshots without RV unchanged).

**Confirmation**: analytical (`tracking.ConfirmStats`, modes KU1+7, KU7, S2) averaged over 12 generalised Gauss-Laguerre nodes of A (`common_a_nodes`, exact on the moments; equal-weight quantiles cut the low tail and were optimistic: 0.8555 against 0.8521 drawn), the beams and the attempts independent at each node, conditional law of B brought back to a Gamma of the same variance (`common_nodes`); Monte-Carlo (`ConfirmSpec`): A drawn once per detection (shared by the pointings and the attempts within T₀), B' per frequency. Measurement (RV, Ku, sequential cluster): KU1+7 at 0 dB, one attempt: 0.898 → 0.852 (drawn 0.852 ± 0.0015); two attempts: 0.985 → 0.957 (0.956); KU7 at 3 dB: analytical 0.902 against 0.919 drawn (Gamma approximation pessimistic at high Pd, without risk).

**Initiation**: analytical (`tracking._fast_initiation_cost`): when the series of misses fits within T₀, the `init_chain` chain computed at each node of A then averaged (`_chain_common`); at each node, the miss of each pointing equals its unconditioned miss × the share of the node (`_miss_nodes`: E[1 − p | A], integration over B' by quantiles, position losses of the law of the pointing), the return to the missed frequency (H2) takes E[(1 − p)² | A] / E[1 − p | A]; Monte-Carlo: A per track, renewed after T₀ (its own timer), B' per frequency as before. Limit: at a node, A is assumed common to the whole attempt, even when the intervals between detections exceed T₀ (the Monte-Carlo, which renews A, will tell). Established tracking is not concerned (same frequency; A and B are renewed together after T₀).

**Tests**: `test_common_part_of_the_power_across_frequencies`, `test_confirmation_with_a_common_part_matches_the_draws`, `test_initiation_chain_over_the_common_part` (not run at the time of writing). **Leftover**: recalibration of β, of the frontal depth and of the frontal RCS of the body by physical optics on the 3D models; at the next N3, RV missions modified (confirmation and initiation more expensive), frozen values to refreeze. **Recalibration by physical optics deferred to V7** (the user's decision of 20 November 2026): β = 0.5 and frontal depth 0.3 m remain in status D for V1.

### Step 5.7, block E: triage of the D statuses, first batch (20 November 2026, model unchanged)

The physical optics recalibration of B8 is deferred to V7 and blocks C and D, never defined, are removed (the user's decisions of 20 November 2026). The 92 parameters in status D of `radar_system.toml` are triaged (triage validated by the user):
- **outside the RF model, moved to V (18)**: `meta.file_version`, the 15 `sim.*` parameters (published constants and the user's choices, scenario tool frozen for V1), `compute.flight_table_entries_max` and `flight_table_bytes_per_entry`;
- **kept in D for V7 (3)**: `targets.RV.frontal_depth_m` and `fluct_fixed_var_frac` (physical optics recalibration), `sky.noise_element_pattern` (real pattern of the element, B17 and B18);
- **value already chosen by the user, moved to V (14)**: S band `usable_lo_ghz`, `usable_hi_ghz`, `duty_max`, `e_buf_trm_j`; Ku band `pae_sat`; `confirmation.confirm_attempts`, `confirm_attempts_max`; `tracking.p_loss_max`, `init_pointing_max_hpbw`, `init_research_sigmas`, `init_research_max_beams`, `pd_research`, `init_research_attempts`, `chain_split`;
- **medians of ranges, moved to V (9)**: the Ku receive chain `band.Ku.rx.*`;
- **to be settled one by one (48)**: aperture and transmission (7), S band (7), Ku band (11), tracking (3), targets (19, last).

Moving to V changes no value (checked: values identical before and after); the cache fingerprint bears only on the values, nothing has to be rebuilt. Tally: 450 V, 51 D.

Parameters settled one by one (20 November 2026, the user's decisions on recommendation):
- **E1** `aperture.rx_taper_edge` = "inscribed" → V: +0.12 to +0.16 dB of receive gain compared with the circumscribed circle, beam ~2 % narrower; far sidelobes higher by 1.2 to 1.6 dB in S (already below −33 dB), by 0.2 to 0.35 dB in Ku (set by the clearance lobes).
- **E2** `aperture.tx_polarisation` = "linear_ev" → V: reference polarisation, without effect on the budget (dual-polarisation reception); the e_u / e_v switching remains option F5 of 3.3.
- **E3** `search_grid.frame_interleaved` = true → V: checked by the timeline of 4.3, eclipse cost fed back in (5.2), imperfect interleaving covered by `load_ceiling`.
- **E4** `power.pae_duty_ref` = 0.10 → V: datasheet convention; effect at most 0.04 dB between 0.05 and 0.20.
- **E5** `coherence.enable` = true → V: switch of the model, false only for comparison.
- **E6** `thermal.ship_heat_rejection_mw` 6 → **8 MW**, V (**model V6.53.1**): equal to the electrical budget of the radar; as the radiated RF leaves the ship, the heat (0.7 to 2.6 MW in the test missions, ~2 to 2.7 MW at 8 MW drawn in transmission) can no longer bind. At the next N3: output `heat_rejection_MW` and `heat_load` changed in the snapshots, no verdict changes (none was beyond 6 MW).
- **E7** `jamming.null_min_offset_hpbw` 1.0 → **1.3**, V (**model V6.53.2**): at 1.0 HPBW the jammer is still in the main lobe (gain −13 dB), against the rule "no null in the main lobe" of `null_depth_db`. First null measured on the receive patterns: 1.46 to 1.56 HPBW on the 0° cut, 1.28 to 1.42 on the 45° cut (depending on the SLL, identical in S and in Ku). At the next N3: only `mission_environment` can change (jammers between 1.0 and 1.3 HPBW no longer nulled).
- **E8 to E17** (S band, Ku band, tracking, targets) → V without change of value: core and edge loss S (2.66-2.88 GHz, 1.0 dB) and Ku (13.7-14.3 GHz, 0.5 dB; 60 % of the usable band against 2/3 in S, negligible difference); PAE S (0.80, 0.2 µs, 0.05) and Ku (0.1 µs, 0.08); Ku reserves (1.2 J, 0.2, τ_max 2.08 ms); `buffer_max_fraction` S 0.2 (τ_max 2.0 ms); `duty_max` Ku 0.65; S roles (SEARCH, TWS, CONFIRM) and Ku roles (CONFIRM, TRACK); Ku losses `finite_precision` and `S_blockage` 0.3 dB; `pd_init` 0.99 (sweep of 3.3), `deception_verify_rate` 1.0, `faraday_uncert_frac` 0.2 (median of 10-30 %); the six `aspect_rcs_db` tables (without effect on the sizing under the `worst` policy); the `rcs_spread_db` spreads (RV, SHIP, DECOY 3 dB, DEBRIS and GENERIC 5 dB, ST 0: with `rcs_sizing_sigmas` = 2, sizing at −6 and −10 dB; the margin is set by this single number) and `depol_spread_db` (2 dB, ST 0; discrimination only); `targets.RV.init_vt_sigma_mps` 1 000 m/s (RV aiming at the ship: 4 % of v_close, consistent with 10 g for 10 s).

**Block E closed** (20 November 2026): 498 V, 3 D, reserved for V7 (`sky.noise_element_pattern`, `targets.RV.frontal_depth_m`, `targets.RV.fluct_fixed_var_frac`). Two changes of value: E6 (V6.53.1) and E7 (V6.53.2). The parameter table above is updated; two lines in it describe parameters that are no longer in `radar_system.toml` (`confirmation.ku_freq_ghz`, `tracking.track_frame_k`).

### Step 5.7, block F, F1: all the exact calculations kept with the mission (29 November 2026, tool only)

Questions M1 to M4 of 13 November 2026, settled by the user on 29 November 2026 (on recommendation, **without a cap** on the number of calculations):
- **M1**: a calculation at the same instant of an unchanged mission (same signature) replaces the previous one; at the same instant of a modified mission, both are kept; at another instant, it is added.
- **M2**: no cap (the user's decision).
- **M3**: a calculation whose mission has been modified since is kept and labelled "stale" (out of date), shown on the volumes for which it was computed.
- **M4**: on opening a mission, the last calculation made is shown (a replaced calculation goes to the end of the list).

Format: the `results` section of the working file becomes `{"kept": [...]}`, from the oldest to the most recent, each element keeping the former content (result, time, instant `t_s`, signature and copy of the mission); the old format (a single calculation) is read back as a list of one element. Rules in `ui/suite/kept_results.py` (without Qt, tested on their own). Interface: "Exact calculation" selector under the badge of the Results tab (instant, time, current / stale; hidden if there is only one calculation); a triangle per kept calculation in a band at the top of the timeline of the Profile tab (green: up to date, grey: out of date), a click on it shows that calculation. Model unchanged (V6.53.2), snapshots not concerned. Tests: `test_kept_exact_calculations`, `test_kept_exact_calculations_marks_on_the_profile` (`tests/test_sim.py`). Size: each calculation keeps its copy of the mission and its result; without a cap, the working file grows with the number of calculations.

**N3 of 29 November 2026** (69.8 min, model V6.53.2, F1 included): 354 tests passed, 3 failures. (1) `test_false_alarms_count_independent_cells`: expected, it reads the frozen outputs from before B9. (2) `test_verdict_on_the_frozen_missions`: a flaw of the test since the refreeze of 14 November (verdict recomputed without the real assembly, hence without `with_reuse`). (3) `test_every_parameter_is_read_by_the_code`: a flaw of the test (`ui/suite/timeline_window.py` imported on demand). Snapshots: the 10 cases differ (17 658 values), **no verdict or constraint state changes**. To be explained before the refreeze: change of the search frequencies of `mission_example` (S01 2.77 → 2.695 GHz at unchanged Pfa; S02 and S03 through the rounding of B9). Not refrozen that day (detail in `tests/snapshots/JOURNAL.md`).

**Refreeze of 29 November 2026** (`7fcd263`): the two test flaws corrected (`with_reuse` removed from the comparison of the frozen verdict, it requires the real assembly and the snapshots compare it; `ui.suite.timeline_window` imported by the test of the read parameters). The change of frequency of S01 also comes from B9: in a quiet spectrum, the frequency is chosen among 3 centres (2.695 / 2.77 / 2.845 GHz) at the default spacing of 1.4 HPBW, only the winner receives the sweep of the spacings; the exact Pfa of S01 differs according to the centre (cells per position) and, rounded to 1/20 of a decade, stays at 2.24e-9 at 2.695 GHz but drops to 2.00e-9 at 2.77 and 2.845 GHz (+0.6 % of cost); the near-tie (< 0.4 % before B9) tips towards 2.695 GHz, final plan +0.4 %. Second N3 (63.0 min, main PC): 356 tests passed, 1 expected failure; 17 656 values different (17 658 on the other machine, 2 floating-point noise values), no verdict or constraint state changed (checked line by line); refrozen from the computed cases, then 14 targeted tests passed.

**F2, on-screen check** (29 November 2026, the user, on a copy of `mission_example`): correct (selector hidden for a single calculation then current / stale, out-of-date calculation greyed out, replacement at the same instant of an unchanged mission, markers of the profile timeline and click, reopening on the last calculation made). Block F finished.

**Closure of step 5.7** (29 November 2026, the user's decision): R0, blocks A, B, E and F done or deferred (A1 to A3 and the B8 recalibration to V7), blocks C and D removed, all the open points placed. **The RF model is frozen at V6.53.2**; any model change now goes through a versioned evolution (V7, V7) or through a justified correction in the `JOURNAL.md`. Step 5.6 (verification, validation and documentation) bears on this frozen model.

### Step 5.6, parameter traceability (29 November 2026, tool only, model unchanged)

**Framing validated by the user** (recommendations retained, question by question): scope = the 501 entries of the model and of the simulator (`[sim]` included) with readers, documentation and history, the 324 `[tool.*]` settings in an annex (value and unit); readers recorded **at run time** (module and function); a **generated Markdown** document in `Documentation/reference/Parameter_traceability.md`; §5 of this document keeps its definitions and justifications, **checked by a test** (values and statuses equal to the file); **complete** history of the changes of value and status drawn from git; collection **during the N3**, with no extra time; the N3 **regenerates the document at its end** and summarises the changes (readers added or removed, values and statuses changed), only if the collection is complete.

**Implementation**: `infra/params.py` (variable `RADAR_PARAM_TRACE`: each process writes each new triplet of entry, module, function into `<dossier>/<pid>.jsonl` at the moment it appears, which loses nothing when a calculation process ends without a normal exit; a module constant is read by `<module>`; off by default); `tests/run_tests.py` (one folder per element of the N3 in `tests/.param_reads/`, local; regeneration at the end if the self-test, all the cases and the suite went to completion); `tests/testbench.py` (a case read back from the cache keeps the readers of its last calculation, same code fingerprint; if they are missing, the case is recomputed); `tools/gen_param_trace.py` (document, reading of the tables of §5 and §8, comparison of the written values, git history in 2.4 s). Measurements before the first N3: 215 of the 501 entries have a line in §5, **no difference** of value or status with the file; 152 changes of value or status found in the history. Tests: `test_param_trace_records_the_readers`, `test_section_5_of_the_documentation_matches_the_parameter_file`, `test_documented_value_reader`, `test_traceability_document_is_current` (skipped during the N3, which regenerates the document at its end); all four passed on 29 November 2026; the first collection of the readers will take place at the next real N3 (the user's decision: two N3 runs already done that day). Known limit: a parameter read only once when a module is loaded (constant) has the module as its reader, not the function where the value acts; their number is given at the top of the document.

### Step 5.6, documentation in English (29 November 2026)

**Decision of the user**: English is the default language of the project; the reference `radar_design` is the single
reference of the model and is also its model note; this journal is rewritten in English as a decision journal, with a
full translation of the history. Done the same day: every model section of the reference ends with its validity,
limitations, verification (221 tests named) and code; the former sections 5 to 8 (parameters, derived quantities,
models and formulas, tool settings) and 10.1 to 10.2 (roadmap, provisional dispositions) of this journal are not
carried over, being replaced by the reference, the generated parameter traceability and the roadmap; the history was
translated in full (steps 0.1 to 3.4 directly, the rest in ten parallel parts checked against the French text for the
same headings, bold lead-ins and code spans, then assembled). The parameter traceability is generated in English and
its column "Reference" now names the section of `radar_design` that describes each parameter; with section 5 gone,
`test_section_5_of_the_documentation_matches_the_parameter_file` and `test_documented_value_reader` were removed with
the code that read section 5. The short French documents were translated and renamed (`Working_notes/README.md`,
`Textures_and_models.md`, `Migration_fast_architecture.md`); the roadmap
follows.

### Step 5.6, interface simplified, tools closing at once, duration of a time profile measured (29 and 30 November 2026)

**Interface of the mission preparation simplified** (requests of the user, one by one, each framed before it was
coded; commit `b9cbdca`):
- The "Selected sector" frame is removed from the panel. The parameters of the selected volume open in a window of
  their own, "Volume": non-modal, every field applied at once as before, opened by a click in the list of the volumes,
  by "+" and by Duplicate (a selection made elsewhere updates it when it is open), its place and size remembered in
  the settings of the user (outside the repository), without a frame, as tall as its content (the tracking-bracket
  table as tall as its rows); on a screen 1 392 px high it holds up to about nine tracking brackets per volume.
- The Navigation group is removed from the panel. The navigation of the instant (instant and UTC, central body,
  altitude and speed, attitude, instant of the exact calculation, errors in red) is shown in a box in the top-left
  corner of the 3D view, in the sphere and in the global view (`gui/view3d.InfoBox`, one VTK text actor per line, as
  the labels of the volumes).
- The global scan zone and the mission settings move to a window "Mission settings", opened by File > Mission
  Settings, in a single form with the same width for every field and no frames.
- The live load and the diagnosis move to a column on the right of the view, stacked: the estimate badge (taller, on
  its own line, its text wrapped instead of cut) and the state of the allocation, then each face, then the constraints;
  the "Diagnosis" fold button is removed and the constraints are always shown; a margin of 10 px on the right; only the
  playback stays under the view. The Results tab keeps its horizontal live-load bar (it has no diagnosis).
- The tables of the exact results (7) and of the time profile (2) are read only; the tick boxes of the volumes still
  show and hide them.

**The tools leave at once when their window is closed** (`gui/controls.exit_now`, `main.py`, `scenario_tool.py`).
Python joined the calculation threads and worker processes still running at exit, so a closed tool went on computing
a profile or an estimate for minutes (two closed instances were found still busy on 29 November 2026 and stopped).
The work file is saved or discarded by the window before; the worker processes stop with their parent (their parent
watch); checked with a thread and a process kept busy for 120 s: the tool closed in 2 s.

**Duration of a time profile, measured on TEST_MOON_VELOCITY_FRAME** (30 November 2026, main PC, the first 3 of its 335
instants, a headless script timing each part): 293 s, 273 s and 468 s per instant. The relief between volumes takes
256 to 291 s at every instant: it computes its exact search plans again each time (16 per instant, with the full lunar
clutter), because the key of its plan cache holds the volume in the ship frame and the whole sky, which change at
every instant. The instant profiles of the estimate are reused within their 1° tolerance (0 s at the first two
instants, 210 s at the third, the sky having moved). A whole profile of this scenario would take 25 to 45 hours; the
figure of "about 9 minutes" given before was only part of the first instant. Options examined: reusing the instant
profiles in the relief is not direct (they are computed at one frequency and keep energies and times, not the
waveforms the relief needs); a relief plan cache with the same 1° tolerance, limited to the fast estimate, would halve
or third the time on this fast-moving lunar scenario (about 12 to 20 hours), more on a slow one; sharing one plan
computation between the estimate and the relief, a tolerance proper to the profile, and fewer instants would add to
it. **Decision of the user (30 November 2026): no change for now**; the measurement is recorded.

### Step 5.6, frozen reference cases (5 December 2026, tool and documentation only, model unchanged)

**Framing validated by the user** ("A+B, full, nothing of C"): A, a verification matrix that links every model of
`radar_design` to the tests that verify it; B, an archive of the outputs of every case of the test bench at the frozen
version, never refrozen; C (comparison with external references) left out. A gap to the archive is **reported, not
failed** (choice of the user): a later version of the model may differ, the gap stays traced.

**Implementation** (commit `63198e1`):
- `tests/freeze_reference.py` copies the snapshots of V6.53.2 (N3 of 5 December 2026: 0 value differs) into
  `tests/reference/V6.53.2/` with a `MANIFEST.json` (version, stamp of the values `e6570f738cff9650`, commit, date,
  tolerance); it refuses an existing archive and a version other than the model's.
- `tests/test_reference.py` compares every case with its reference at a relative 1e-9 and writes a `ReferenceGap`
  warning and `tests/.reference_diff_last.md` (values that differ, key figures that changed).
- `tools/gen_reference_cases.py` generates `Documentation/reference/Reference_cases.md`: part A, the matrix, drawn from the
  test citations of the "Validity, limitations and verification" subsections of the design note (no separate
  register), each test with the first sentence of its docstring; part B, one sheet per case (what it exercises, verdict,
  limiting resource with and without margin reuse, key figures). The N3 regenerates it at its end.
- The design note now cites every test of the radar model: 267 of 323 (the tests of mission settings, array errors,
  frames, interface and infrastructure were added, with paragraphs where a section had none); the 56 others are the
  scenario simulator, outside the model. The 52 tests that had no docstring received one, written from their body and
  parameters. **Test values, not radar performance.**

### Phase 6: RCS of the calculator in Truth, full attitude and launch of the RVs (6 December 2026, decisions only)

**Context recalled by the user**: the project serves a video game set in 2050; deviations from real life are
acceptable when they simplify.

**RCS of the objects from the SER calculator** (step 6.3, Truth):
- an RCS file of the calculator is **assigned per object**, with a **default per class**: FR for the RV class (FR_B
  selectable as a custom file for a situation it fits better); the other classes keep their aspect table for now
  (FR only at first, the others later);
- the radar's target classes `[targets.*]` stay the designer's approximate models (decision of 1 December 2026); the
  radar is **left as it is**, adjusted later if needed;
- the RCS is read **at the frequency actually transmitted** (interpolated between the calculator's frequencies), not a
  band mean;
- a **compact truth table** exported by the calculator (the S3 file is 4.5 GB per model): the radar's S and Ku bands,
  **0.5 deg** el / az grid, VV and HV, the stamps of the model; proposed: the mean RCS and its local fluctuation law per
  cell (in Ku the lobing, about 0.2 deg for a few metres, is not resolved by the 0.25 deg grid of the calculator);
- the **RCS offset drawn from the class spread is removed** when an RCS file is loaded (in time every class will have a
  default file);
- the F-117A model of the calculator was a personal test: never a truth model.

**Full attitude of the RVs** (needed to read an el / az map):
- an RV's velocity need not lie along its body axis: under a strong manoeuvre the attitude thrusters orient the body,
  hence the fixed main engine, toward the wanted thrust; the scenario editor and what follows from it give the RVs a
  full attitude, as the ships;
- **V1, option B**: the attitude follows the commanded thrust direction (attitude type `thrust`), the trajectory
  unchanged; **V7, option A** (roadmap, open points): the attitude drives the thrust, propagation and attitude coupled;
- agility of an RV: **360 deg/s and 360 deg/s2** on every axis; off thrust, the seeker is aligned on the target; thrust
  along the nose (+Z);
- the radar's RV class is not changed: the propulsion values below go to new Truth-only keys.

**Launch of the RVs from the ships** (Truth simulates our own interceptors too):
- every fired RV, friend or foe, is launched by a ship and leaves it; in the editor each ship holds its RVs under it
  in the Elements tree; standalone RVs appearing in flight stay possible;
- NISO: two blocks of cells 180 deg apart, on the back and the belly (ship +-Y; the radiators lie in the "wings" plane,
  ship +-X), each 16 sets of 2 x 4 cells (128 cells, 256 on the ship), measured on `assets/models/LP_NISO.obj` and
  rounded: flat deck at y = +-7.10 m, x from -4.00 to +4.00 m (two sets across, 0.80 m apart), z from -106.70 to
  -89.30 m (8 sets along, set pitch 2.20 m, cell pitch 0.90 m); cells normal to the deck; the 16 sets fire in parallel,
  one shot every 0.5 s per set; the block on the target's side fires by default;
- enemy ships (simple rule): cells normal to the hull at mid-length on the side facing the target, every RV from the
  same point, the same intervals as NISO;
- ejection 75 m/s, ignition 10 m from the ship; solid main motor, single burn, 25 g axial, 3 km/s; attitude and divert
  system (DACS; on FR, 16 lateral carbon nozzles in 8 pairs) 75 g lateral, separate budget of 1000 m/s; all to test in a
  scenario and editable;
- order of work validated: parameters, scenario format, flight, attitude, editor, then the RCS truth tables, an N3
  and a commit after each stage that touches the model.

**Flight rules completed by the user later on 6 December 2026**:
- guidance: proportional navigation takes over **during the main burn, as soon as the pitch-over ends** (the axial
  thrust then follows the guidance command instead of the intercept point); the divert system adds its lateral share
  within its own budget;
- intercept point (PIP): predicted with the target at **constant velocity**, recomputed at every step;
- pitch-over between ejection and ignition: **limited by the RV agility** (360 deg/s, 360 deg/s2);
- salvos: the sets are filled **from fore to aft**; beyond one shot per set, the next shot of each set leaves 0.5 s
  later;
- enemy ships: the common launch point lies **10 m from the hull axis** (game value, no model of the hull);
- **gravity** (central body, J2, other bodies) applies over the whole flight, as for every object;
- the limited pitch-over **drives the thrust direction**: the main motor thrusts along the real nose given by the
  attitude (for the launched RVs this departs from option B, where the attitude does not drive the trajectory);
- the **main motor and the DACS together realise the PN command**: the motor's 25 g along the real nose plus the
  DACS lateral acceleration (up to 75 g, within its 1000 m/s budget);
- NISO cell layout confirmed: 4 cells across x and 2 along z per set; fore = toward the nose (+Z), the set nearest
  ship z = -89.30 m fires first; the deck values are in the ship frame (the OBJ turned 180 deg about X, z = 0 at the
  apertures' station, `ship.model_array_station_z_m`);
- the ship's centre of gravity stays **at the centre of the model** for now (`ship.model_cg_z_m = 0.0`, ship
  z = -59.298 m).

Specification for the implementation of the flight, with every variable, the reasoning, the points still open and
the places in the code: `RV_flight_specification.md`.

**Identifiers and step C settled by the user (6 December 2026, detail in `RV_flight_specification.md` §4-5)**:
- internal id of a launched RV from the stable id of its ship: `ship/RV#<k>` for the ownship, `<object id>/RV#<k>`
  for an enemy ship; the views show the launcher's display name (`ship.name` never enters an id: `row_seed`,
  `first_change`, `checkpoint` and `restore` work on ids);
- C1 motor / DACS: PN command below 25 g -> resultant 25 g in its direction; 25-79.06 g -> exact; above -> saturated
  at 79.06 g (sqrt(25^2 + 75^2)); DACS budget debited by the lateral acceleration delivered;
- C2 end of the pitch-over at 0.01 deg (`REACHED_TOL_DEG`); C3 PIP: the ship's CG, an object or a group member, target
  at constant velocity, recomputed every step;
- C4 initial velocity = ship velocity + w x r + ejection; nose along the cell normal; C5 enemy ships eject at 75 m/s
  too;
- C6 DACS budget spent during the burn too, gravity losses not counted; the DACS is intermittent, to keep divert for
  after burn-out;
- C7 record per launched RV: launch, ignition, end of pitch-over, end of burn, motor and DACS delta-v used, budget
  empty, miss distance.
Remarks to check before coding (specification §4 bis): C1 below 25 g (sideways push, direction undefined near a
zero command), the reserve rule of C6, `miss_distance_m` = the existing `miss_km`.

**Remarks settled by the user (6 December 2026, the recommended options)**:

| Remark | Options proposed | Decision |
|---|---|---|
| 1, C1 below 25 g | (a) lateral part = PN command, motor surplus along the line of sight toward the target, nose on the 25 g resultant; (b) surplus along the RV velocity; (c) rule kept as written | **(a)**: direction always defined (a zero command gives a push straight at the target), no overcorrection, closing speed raised; below 25 g the pointed nose realises the command, the DACS works during the burn only from 25 to 79.06 g and to make up the agility lag |
| 2, C6 reserve of divert | (a) reserve in m/s kept for after burn-out; (b) dead band in g; (c) no DACS during the burn | **(a)**, reserve **700 m/s** (new key `sim.rv_launch.dacs_reserve_mps`): at most 300 m/s spent during the burn, then the motor alone; after burn-out the remainder serves the PN |
| 3, C7 miss distance | `miss_distance_m` = `miss_km` x 1000 | **confirmed**, no second computation |

Launch rules for step B1 (user, same day: "a game detail", "a gameplay mechanic, the player decides"): a full NISO
block hands over to the other block (both full: the cells are used again, no limit); no cell limit for the enemy
ships; any target except the launcher itself and its own RVs (an enemy ship may fire at NISO's RVs).

Method for the coding (user, same day): the documentation is updated before any code; the code is written in small
steps (A1, B1-B2, C1-C6, D1, E1; tracker in `RV_flight_specification.md` §8), each ended by a commit and a push so
that the work resumes at the first unchecked step.

**Coding, steps A1 to C4 done (6 December 2026, one commit and push each; detail and choices in
`RV_flight_specification.md` §4-5 and the tracker §8)**:

| Step | What | Choices settled by the user (the recommended options unless said) |
|---|---|---|
| A1 | `[sim.rv_launch]` (22 keys, then `turn_step_s`), `truth/rv_launch.py` (load-time checks, derived values: burn 12.24 s, DACS 300 m/s in burn, 79.06 g, 128 cells per block) | values of the specification; min / max and across / along as separate keys |
| B1 | scenario list `launches` (ownship and SHIP objects), ids `ship/RV#<k>`, `<id>/RV#<k>` | a full NISO block hands over to the other; no cell limit for enemy ships; any target except the launcher and its own RVs (an enemy may fire at NISO's RVs); `target` required; object ids without "/" |
| B2 | live editing: `first_change` RV by RV, `affected_rows` | - |
| C1 | one row per launched RV after every object and group (existing results unchanged), salvo 16 per 0.5 s, cells fore to aft, block auto at the launch | row order after the objects and groups; implementation choices (salvo delay per launch, cells reused after 256, ownship's RVs `friendly`, no launch when the launcher is gone) |
| C2 | ejection: launcher velocity + w x r + 75 m/s along the cell normal; enemy point 10 m from the hull axis on the target's side | hull axis: +Z of a ship flying waypoints, else its inertial velocity (class SHIP default); NISO rotation: its flown attitude's rate |
| C3 | pitch-over from the ejection toward the predicted intercept point (bounded slew 360 deg/s, 360 deg/s2), ignition 10 / 75 s after the launch, 25 g along the real nose for 12.24 s | ignition 10 m from the cell; PIP |dr + dv tau| = V tau (V the motor's delta-v left); the ships' slew law; RV starts with the launcher's rotation; `turn_step_s` = 0.01 s while an RV under thrust turns |
| C4 | PN from the end of the pitch-over, motor + DACS (rule C1(a), exact 25-79.06 g, saturated above), DACS 300 m/s in burn then motor alone, after burn-out DACS alone with the nose on the target, ballistic after the PN end | nose between 25 and 79.06 g in the plane (command, line of sight) on the target's side; acceleration held per sub-step; seeker on the target after burn-out; DACS off and attitude frozen after the PN end |

Tests (`tests/test_sim.py`, run with the user's OK): `test_rv_launch_parameters`, `test_rv_launches_format`,
`test_rv_launches_live_changes`, `test_rv_launch_rows_and_cells`, `test_rv_launch_pitchover_and_burn`,
`test_rv_launch_guidance_and_dacs`; the whole file 78 passed after C4. First engagements (target 300 km ahead,
closing at 2 km/s): non-manoeuvring target hit (miss below 1 cm, DACS 155 m/s); a target accelerating 2 g during the
whole approach empties the 1000 m/s and escapes (8.4 km). Game value given by the user for information: a NISO-type
ship accelerates about 1.3 g at most (values unchanged).

C5 (same day): `Truth.rv`, the record of each launched RV at the time of the record (point C7, plus launcher,
target, block, cell and whether it left), written to the `.npz` journal; `test_sim.py` 79 passed.

C6 (same day, the user: "work on your own without asking"): numpy = numba on a launch scenario (records equal to
the bit), an enemy RV hits NISO (miss below 1 um), a live edit of the launches resumes as a full run; cost: a
128-RV salvo 7.9 s for 90 s simulated against 0.12 s for one RV (the Python loop of `_rv_control`; compiling it
is the remedy if needed); `test_sim.py` 82 passed.

D1 (same day; questions answered by the user, coded question by question, "work on your own up to Q4"):

| Question | Answer | Implementation choices |
|---|---|---|
| Q1 launched RVs | attitude `rv_m` recorded in Truth, the geometry reads their nose | columns after the waypoint flyers (`att_cols`); no change without launches |
| Q2 standalone RVs | (a) attitude type `thrust` by default for every RV without waypoints (group members included); existing RV aspects and references change | initial nose on the velocity relative to the ship (former G5 rule), at rest; commanded acceleration = burns + PN (class bound) + Singer, gravity not counted, impulses ignored (no duration); paths unchanged (V1) |
| Q3 off thrust, no target | attitude held | "target" = the target of its `pn` manoeuvre (seeker), also before PN starts |
| Q4 off-thrust threshold | 0.1 m/s2 (`sim.rv_launch.thrust_min_mps2`) | - |
| Q5 RVs flying waypoints | agility 360 deg/s, 360 deg/s2 | bounds per class (`attitude.limits`): RV the `sim.rv_launch` agility, SHIP and the ownship `repointing.*`; an RV waypoint's `rate_dps` up to 360, the editor's form bounded the same way |

Cost (Q2): a Python loop per RV made `TEST_MOON_INTERCEPTION` (35 RVs, 2500 s) 26.7 s instead of 1.1 s; compiled and
parallel (`fast.thrust_attitude_all` / `_par`, `fast.quats_of` for the record, the geometry reading the RV
attitudes at all instants at once): `TEST_MOON_INTERCEPTION` 2.1 s against 1.1 s, `TEST_MAX_LOAD` (200 RVs, 600 s)
2.2 s against 1.4 s, `jupiter_opposition_mass_engagment` (300 RVs, 3600 s) 7.9 s against 2.7 s, its geometry
1.0 s against 0.9 s (10.4 s before vectorising). The waypoint flyers keep their former geometry code (references
unchanged for them).

E1 (same day; the user validated every recommendation): a launch is an action "Launch" of the launcher's action
list (E1-1), a child of its ship in the Elements tree (E1-2), new: 1 RV at the playback time toward the first
object (ownship) or the ownship (enemy), block auto (E1-3), targets every row the validation accepts but the launcher
and its own RVs (E1-4), launches of a class changed away from SHIP kept, refused by the validation, removable (E1-5),
a launched RV clicked in the 3D view chooses its launch (E1-6). Seen while testing: the editor's preview
(`sim/preview.py`) does not fly the launched RVs (no motor, no guidance: ballistic from the ejection); the real
computation (`sim.run`) does.

Preview (same day, the user chose option a): the editor's preview flies the launched RVs, at fine steps up to their
burn-out (0.1 s, 0.01 s while turning under thrust), then as the guided rows; their control at each of their steps,
their thrust as an inertial burn of the compiled preview step. On the test engagement: hit (miss below 1 um), pitch-over
end 6.03 s against 6.00 s, DACS 144 against 155 m/s; a 16-RV salvo previews in 0.2 s (8.75 s before, flying
ballistic). Approximation kept: after the burn-out the DACS is held over the guided rows' preview steps.

**State**: steps A1 to C6, D1 (Q1 to Q5), E1 and the launched RVs in the preview coded and tested (`test_sim.py`
88 passed); N3 PASSED in 70.0 min (6 December 2026), the 10 reference cases unchanged (0 value differs).

**Step F, the calculator's RCS in Truth** (6 December 2026, recommendations F-1 to F-8 validated by the user; detail
and tracker in `RV_flight_specification.md` §8): F-1 truth grid 0.5 deg, each cell the mean power of the calculator's 0.25 deg points (weights 1/4, 1/2, 1/4 per axis) plus their standard deviation in dB (for the future fluctuation law); F-2 three powers per cell PV, PH and the cross term C, so that the dual-polarised receiver gets sigma(psi) = cos^2 psi PV + sin^2 psi PH + 2 sin psi cos psi C for any angle psi of the transmitted e_v from the target's V; F-3 the 4 calculator frequencies that bracket each radar band (S 2.455-3.000 GHz, Ku 13.364-15.000 GHz), linear in power between them; F-4 Truth reads at the band centres today, the reader takes any frequency (radar in the loop, 6.4); F-5 tables versioned in `app/assets/rcs/`; F-6 default file per class `[sim.rcs_files]` (RV = FR), `rcs_file` per object or group (`none`: the class model); F-7 a scenario `rcs_offset_db` is still added to a table, the drawn class offset is not; F-8 FR only, FR_B once recomputed.
Coded: export `SER_CALCULATOR/tools/export_truth.py` -> `assets/truth/rcs/FR_truth.npz` (25 MB); reader
`truth/rcs_truth.py`; the geometry reads the table by the full attitude of the object and the polarisation angle of the
transmitted field (the owner face's e_v); editor field "RCS file". Figures (FR, nose cell): S 2.818 GHz -2.9 dBsm,
Ku 13.909 GHz 1.9 dBsm; cell spread median / 95 %: S 0.77 / 2.35 dB, Ku 1.99 / 5.08 dB; cross term within
sqrt(PV PH) everywhere. Geometry of the RV demo scenario (32 rows, 150 s): 0.15 s. `test_sim.py` 91 passed.

**State**: steps A to F coded and tested; N3 PASSED in 81.5 min (6 December 2026), the 10 reference cases unchanged (0 value differs).

### Phase 6, end of 6 December 2026: RV launch and pointing, data box, radar in the loop framed (6.4-1), progress of the exact calculation

**RV launch dispersion and pointing** (detail and trackers in `RV_flight_specification.md` §7 and §9):
- D-4: the main motor's acceleration drawn per launched RV, **1 % at 1 sigma**; the **delta-v is fixed**, the burn
  time follows (dv / own acceleration);
- D-5 (thrust misalignment) **cancelled for now** (the user: its effect seems small), **added to the V7 features**
  (`Roadmap.md`);
- **pointing jitter of every RV**, whole flight: the user noted that with a seeker always on OWNSHIP the RVs kept a
  constant RCS (a perfect aim); the seeker (AD) and the attitude control are not ideal: **0.5 deg each, every axis
  (roll included)**, sums of **3 sines in 0.2-2 Hz** per RV, seeded; applied to the attitude at read time, the
  trajectory unchanged (Truth only, `truth/rv_pointing.py`). N3 PASSED in 47.6 min.

**Data box of the 3D view** (full mode, every object): the RCS on **two lines, S and Ku, in dBsm with the m² in
brackets**, and the aspect as **el / az** wherever the attitude is known (calculator tables, full attitudes; shown "as
an indication"), the single angle off the nose only for the objects known by their nose. The RCS fluctuation is real
in Truth (the cell's spread of the calculator) and a model choice on the radar side (Swerling): drawn with 6.4.

**Operator manual**: written at the very end of the development, **step 7.1** (step 5.6 closed without it).

**Bug of the mission preparation** (found by the user): paused, the scenario still advanced in RMP; the read-only
view embedded in the global view kept its own clock and the Space shortcut. Fixed (`a7bc208`), confirmed by the user.

**Radar in the loop, step 6.4, framed** (decisions Q1-Q6, interface I1-I7, oracle O1-O4 and tracker in
`Radar_in_the_loop_specification.md`): deferred run writing a radar journal; look by look with fast tables; the
Pmiss plan computed at `t_nav_s` held fixed for the whole run; order S detection, Ku confirmation, tracking; friendly
objects detected like the others (flagged by the data links); no run-time target for the exact mode. Interface:
the plan is the exact calculation kept at `t_nav_s`, its detailed plan **rebuilt** at the run's start and checked
identical (rtol 1e-9, cached next to the mission); navigation from the scenario's stream; Hermite states between the
records; new package `radar/loop/`, which never imports `sim/`. **The radar never receives an identity** (the user: "the
radar does no classification (identity), only attempts at a radar characterisation, completed at CMS level by a
behavioural characterisation"): the oracle answers a look with measurable echoes only, the association echo -> object
goes to a separate scoring file. Oracle: an echo within **3 HPBW** of the beam axis; none from an object occulted by a
body, absent, destroyed or impacted; an object masked by the ship's structure keeps its echo (its loss in 6.4-3).
**I6 b** (after the user's run on TEST_MOON_RV_ATTACK): the rebuild **skips the operator's diagnostics** (saturation table with
its critique, redundancies: the plan never depends on them, they are never computed during a run either) and the
identity check leaves them out on both sides. 6.4-1 coded (tasks a-e; `tests/test_loop.py` 6 passed); task f (the
identity on a real mission) waits for a kept calculation of TEST_MOON_RV_ATTACK.

**6.4-1 f, identity on TEST_MOON_RV_ATTACK** (7 Dec 2026, second machine; the 06:33 run on the main PC abandoned): the first
rebuild (1715 s) was refused, '/warnings: 18 items rebuilt, 19 kept': the filter of I6 b left out the warnings
starting with 'saturation:' but not the one of the table's critique ('saturation critique: cumulative cut back by
bisection ...', `radar/plan/margin.py`), which the rebuild never computes. Fix: `radar/loop/plan.SATURATION_WARNING_PREFIXES`
(both prefixes). Second rebuild 1666 s: **identical** (radar and scoring journals written). Not a model or parameter
change; the plan itself was never in question.

**Fingerprint of the derived files**: the setting `[tool.loop] plan_identity_rtol` had entered the fingerprint of
`radar/estimate/cost_table.json`, which RMP then said stale ("fast estimate ... cost_table.py"); `tool.loop.` is now left out of
the fingerprint like `sim.` (the settings of the radar in the loop never change the cost table).

**Progress of the exact calculation in RMP** (requested by the user on the model of the SER calculator; decisions
P1-P4 and tracker in `Exact_calculation_progress_specification.md`): the weight of each part of the work is its
**last measured duration** (per sector and per mission-level pass, an estimate for a part never measured); the grain
inside a sector is **the batches of candidate frequencies then the plan**; a **time left** is shown; the progress is
also **written to a file** next to the mission (`<mission>.progress.txt`). The bar never goes backwards nor past the
end of the sub-step running. Without a progress file the calculation is unchanged (equality test).

**Measured on TEST_MOON_RV_ATTACK** (two volumes, the user's run in RMP at `t_nav_s` = 330 s): the sectors take 3 min (S01, the
whole sphere to 500 km with 150 tracks, 109 s; S02 27 s); then 6 min without an event (assembly, now its own stage
"Assembly"), the global optimisation passes about 4.5 min each, reallocation 8 min, relief 6 min, after which **the
relief computes the mission again** (its passes now labelled "Relief re-run - ..."); the saturation table of the
second run was still running after **more than 80 min**. A performance risk for the operator's exact calculation,
to be recorded with the total duration (`performance-risks`).

**Saturation table** (the user, after the run above): the code is **kept but never run by default**; a mission asks for it with `compute_saturation` (case "Compute saturation limit" of the mission settings in RMP, with a warning that the calculation will probably be very long the first time the mission is computed). Nothing else uses the table (plan, allocation, reallocation, margin reuse, peak, verdict state, Monte-Carlo, report, radar in the loop); it was shown only by the command line. Test `test_saturation_table_only_when_asked`; the frozen snapshots holding the table differ until refrozen (N3).

### Phase 6, 7 December 2026: RMPv2 framed (real-time test of a radar configuration, decisions only)

Discussion after the N3 of the main PC: the exact calculation is the best plan found at **one instant** (not a global optimum: discrete candidates, design rules [D]); the Timeline replays that fixed plan over the longest revisit (at most 60 s) with stationary statistics; projecting the exact calculation in time is out of reach (about 28 min per instant on TEST_MOON_RV_ATTACK), and so is the fast estimate near a body (5 to 9 min per instant, clutter).

**Decisions of the user**: the target is a real-time play of the test scenario (x1, up to x100) after a preparation stage without a duration limit (1 to 2 h, whole PC and GPU, UE5 not loaded); the pace not held slows the play down (shown), never the fidelity; +/-10 % against the exact calculation; Truth shown or hidden (CMS view); a session log. Tool: **RMPv2**, new, in the V6 repository, **shared core**; RMP kept untouched (tag `avant-RMPv2-2026-12-07`). 6.4-2 to 6.4-6 absorbed into one engine (played and headless modes). R1 (look engine) decided as recommended: online scheduler with the present rules, scan-order dwells, common S / Ku slots, SNR by tables within +/-0.5 dB, log-normal RCS fluctuation per look (cell spread sdV / sdH), the detection decision of 5.4, Poisson false alarms per look, structure masking as an SNR loss (dense scene deferred), seed per session, TEST_MOON_RV_ATTACK as reference scene, numba on the CPU first, play clock 50 ms. Detail: `RMPv2_specification.md`.


### Phase 6, 7 December 2026 (late): RMPv2 engine fidelity against the exact calculation, fix A, option B1

- Measured (TEST_MOON_RV_ATTACK, sector S01, 200 s): the engine's search transmit time per face is +24 % above the plan's time
  fraction (0.00583 against 0.00465); confirmations within 0-7 %. The engine replays the scan order (step 4.3 bis)
  faithfully: the gap is between the scan order and the plan, in two causes that multiply.
- Cause A (+12 %): the scan order read the 5-deg report bins (wf_by_bin), whose pulse is shortened to the bin's widest
  angle, while the plan shortens the pulse per 1-deg bin. User: fix it in the shared core. Done, V6.53.3 (sector key
  scan_tx_by_bin; radar/plan/scanorder._bin_time reads it, the 5-deg bins only for a result without it). Effect on the test
  missions: scan frame transmit time -5 to -20 %, scheduler timelines by microseconds; no verdict, waveform or key
  figure changed. N3 (84 min) and refreeze. The Timeline window, the scheduler and the Monte-Carlo timelines (M2)
  carried the same bias since step 4.3 bis.
- Cause B (+3.5 to +12.6 %): the real hexagonal lattice of the scan has more pointings than the plan's analytic count
  (area / cell), mostly at the edges and off axis where pulses are longest (TEST_MOON_RV_ATTACK: 817 against 799 per face, 19
  against 13.3 at 70-75 deg). Physical: the engine is closer to reality, the plan is optimistic. Options proposed: B1
  the plan counts on the real lattice, B2 analytic edge correction, B3 budgets corrected after the optimisation, B4
  the engine plays the plan's count (advised against), B5 accept and show. User: B1, measure its cost and its effect
  on the verdicts first (measurement running, positions_table replaced in memory on the 9 test missions; the surface
  classes' lattice per class is approximate in this measurement). The reference version stays V6.53.2 until B1.
- Also in R1 g: idle faces bring their next search dwell into the common slot (B3 alignment): S slots 163 738 ->
  41 140 per 100 s on TEST_MOON_RV_ATTACK; slot share 0.80 % against 0.48 % in the model (most of it is cause A and B), to recheck
  after B1.

### Phase 6, 8 December 2026: RMPv2 B1, the exact calculation counts its search positions on the real lattice (V6.53.4)

- Measurement (RMPv2_specification.md 7.1, 9 test missions): search time +1 to +9 % on most sectors, up to +29 %;
  4 missions of 9 change verdict state. Two earlier runs were void (the replacement lived in the script's worker
  only; the optimizer's own pools counted analytically): the script forces RADAR_MAX_WORKERS=1.
- Decisions of the user: points 1-3 of the handover kept (lattice as the scan order, keep > 0.5, one lattice for the
  surface classes); a cache first (exact key per face, swept zone and lattice step; lattice_cache_size 4096 per
  process; no disk cache); B1 in the SHARED core, RMP corrected too (a bias of the model, not a real-time addition;
  T2 read accordingly); the fast estimate to be aligned on the lattice next (option a).
- Cost: lattice build 5.6 s against 1303 s in the measurement on mission_target_library (78 % of the calls reused);
  no vectorisation needed.
- N3 (58.9 min): 406 passed, 5 failed, all tests written for the analytic count; fixed, refrozen (JOURNAL),
  reference cases V6.53.4 archived. Left: scan_tx_vs_plan.py and engine_vs_plan_loads.py after the TEST_MOON_RV_ATTACK exact
  calculation is redone in RMP; step B1-e (fast estimate on the lattice) to frame.

### Phase 6, 8 December 2026 (evening): RMPv2 B1-f, pointings beyond the scan limit brought back to it (V6.53.5)

- Why: the lattice kept points of occupancy squares straddling the scan limit, up to ~0.3 deg beyond it, where
  nothing is playable (test_nothing_playable_outside_the_bands_or_beyond_scan_limit); the plan already counted them
  at the limit, the scan order and the engine pointed them beyond it.
- Decisions of the user (recommendations kept): radial projection onto |(u, v)| = sin(limit) in scanorder.lattice
  (scan order, engine and plan together); every projected point kept, no merge of close neighbours (count unchanged,
  time prudent); r_max a required argument (in the lattice cache key); MODEL_VERSION 6.53.5; order: B1-f, then the
  TEST_MOON_RV_ATTACK exact calculation redone in RMP and the scan_tx_vs_plan / engine_vs_plan_loads checks, then B1-e.
- Detail: a projected point sits on a whole degree (75 / 70 deg); scanorder.pointing_theta_deg adds 1e-9 deg so
  that round-off never drops it into the bin below (evaluated at lim - 0.5 deg, optimistic).
- N3 (46.0 min, main PC): 411 passed, 1 failed not B1-f (test_every_parameter_is_read_by_the_code missed the imports
  of radar.loop.engine / radar.loop.tables, order-dependent; fixed); 252 values changed, all small (largest -0.23 %), no verdict
  or waveform change; refrozen (JOURNAL), reference cases V6.53.5 archived.
- TEST_MOON_RV_ATTACK exact calculation redone (8 Dec 21:25): NOK (10 constraints of S01: confirmation mode P2, 9 track brackets
  P3). Cause, a fault of the tool: the points on the limit sat in the 1-deg bin [75, 76) (the +1e-9 deg above), which
  made a 75-80 deg report group; tracking._groups judges a group at its upper edge, 76 deg, beyond the Ku scan limit
  (75 deg): 0.7 % of the positions "out of Ku reach", no admissible confirmation mode, 1.04 tracks of 150 lost.
  B1 (V6.53.4) had the same fault for its points 0-0.3 deg beyond the limit (the mission_veille500 VEILLE_KV
  confirmation NOK of its refreeze is likely this artifact). User 8 December 2026, option b (recommended): a pointing
  on the limit belongs to the last bin INSIDE the cone, [lim - 1, lim], evaluated at its centre as every bin
  (scanorder.pointing_bins); no bin, report group or Ku judgement beyond the limit anywhere. V6.53.6; option a
  (clamp only the groups' angle in _groups) left aside, it fixed one reader only.
- N3 (55.6 min): 413 passed, 0 failed outside the snapshots; 1314 values changed, mission_veille500 VEILLE_KV
  confirmation mode back to KU1+7 (confirms the B1 NOK was the same artifact); refrozen (JOURNAL), reference cases
  V6.53.6 archived.

### Phase 6, 9 December 2026: RMPv2 B1-e, the fast estimate counts its search positions on the real lattice (V6.53.7)

- Framed 8 December (spec 7.2, all 7 proposals kept): path A only, count on the exact calculation's raster
  (sphere_res_deg 0.2 deg), track split and Pfa bucket analytic, live cost measured first.
- Live cost (tools/rmpv2_fidelity/b1e_live_cost.py, TEST_MOON_VELOCITY_FRAME, 5 instants, second machine): +2.8 to +3.5 s
  per instant (0.2-deg masks ~1 s, lattice cold ~2 s, warm 0.12 s; raster 0.7 s once per eps window) against a live
  estimate of 2-21 s with cached profiles and 64-181 s at the first visit, in the estimate's worker. The +0.5 s
  acceptance was not met. Question to the user: (a) accept, criterion "extra <= 15 % of the live estimate, off the
  window's thread"; (b) optimise first (cached masks, vectorised lattice); (c) the 0.5-deg display grid (refused in
  decision 1, undercounts). User: **a**.
- Coded (V6.53.7): cost_estimate.lattice_scale, per owner face and 1-deg bin N_lattice / N_analytic (N_lattice from
  optimizer.positions_table, the plan's code and lattice cache; lattice points of a bin without grid cell given to
  the nearest bin of that face, the face total kept; cached with lattice_cache_size entries), applied to path A of
  allocation_demands and to estimate_sector_faces (positions, energy, S time; track split kept analytic). Test
  test_fast_estimate_positions_are_the_plan_lattice_count.
- N3 (59.3 min, second machine): 414 passed, 0 failed outside the snapshots; 384 values changed, all in the fast
  estimate (positions +1.3 to +5.8 % per mission, up to +21 % on a horizon volume and x2.3 on a 1.6-position edge
  volume), plus a tie label in the exact run of mission_veille500 (CONE_D2 limited by "ship energy" -> "F2 energy",
  loads equal to 1e-11); exact calculation, waveforms and verdicts unchanged; refrozen (JOURNAL), reference cases
  V6.53.7 archived.
- Order of RMPv2 changed (user 9 December 2026): a minimal R5 (clock, Truth / radar view, raw detections on TEST_MOON_RV_ATTACK
  with the fixed plan) right after R1 (R1 g numba, R1 h), before R2-R4 (spec tracker row R5-min).
- Left: exact vs estimate again on TEST_MOON_VELOCITY_FRAME t=0 (V6.45: -12 / +6 % per face); engine calibration x1.5;
  scan_tx_vs_plan.py on the mean of the 3 shifts.

### Phase 6, 9 December 2026 (afternoon): RMPv2 engine calibration phase (framing, spec section 8)

- The "engine calibration x1.5" left open by B1-f-4 is the measurement window: 200 s of TEST_MOON_RV_ATTACK measured against a
  calibration interval of 300 s, the first calibration of every face released at t = 0 (one per 200 s against the
  plan's one per 300 s). A real point remains: the four faces deaf together at t = 0.
- Questions to the user and decisions (all as recommended): Q1 the diagnostic over 600 s, calibration compared by
  count too; Q2 fixed stagger, face k at k x 0.25 x interval, Ku offset by 0.125 x interval; Q3 first proposed in the
  shared core, then corrected before coding: the offline scheduler of RMP builds one window per face and band with
  one calibration at t = 0 to measure its delay, a phase would push it out of the window and the faces are
  independent there: **the RMPv2 engine only**, RMP unchanged (no model version, no snapshot); Q4 scan_tx_vs_plan.py
  on the mean of the frame shifts; Q5 the TEST_MOON_RV_ATTACK check on the main PC (the plan rebuild crashed on this machine,
  BrokenProcessPool in the tracking budget, cause not verified).


### Phase 6, 9 December 2026 (evening, main PC): R1 g-4 and C-4 measured, g-5 deferred, checkpoint resume defect (V6.53.8)

- g-4 on the main PC (TEST_MOON_RV_ATTACK, 300 s): fast engine headless x162, played x113 (x100 required met, x150 aimed not
  met in played mode), Python x67. **g-5 (oracle compiled) not now** (user): looked at again at the MVP (R5-min) if
  needed; options then the pre-filter alone (about x150-170 estimated) or the whole oracle.
- C-4 on the main PC (engine_vs_plan_loads.py, 600 s): calibration S and Ku x1.000 on the 4 faces (2 / 2), search
  x1.000, confirmation 0.97-1.03: the x1.5 closed. No tracking class in the TEST_MOON_RV_ATTACK plan: tracking engine / plan to
  compare elsewhere (or R6).
- **Checkpoint resume defect.** A volume relieved in full (RELIEVED) took rr_est_mission_s from its first plan, by a
  side effect: in a fresh run the mission totals of the first pass had written the key into that same dict; in a
  resumed run the first plan was read back from its checkpoint (written before the totals) and the "assemble" part
  too, so the key was missing; _mission_totals itself skipped every volume not OK. A resumed calculation then
  differed from a fresh one. Decisions (user, all as recommended): (1) **option b**: the in-mission revisit of a
  RELIEVED volume is the slowest in-mission revisit of the volumes that relieve it (its own target when none is
  found), set by _mission_totals at every pass; (2) MODEL_VERSION 6.53.8, REFERENCE_VERSION V6.53.8; (3) a test on a
  small synthetic mission (the pair A5_SHORT / B5_LONG of mission_redundancy_demo): fresh run gives B5_LONG the
  revisit of A5_SHORT (5 s; 10 s before, its own target), and a run interrupted after 1 part, the middle part and
  the 2 last parts (inside the relief pass), then resumed, gives the whole result of an uninterrupted run
  (test_resume_with_a_volume_relieved_in_full; failed on the old code, passes). The snapshots do not hold the revisit
  of a RELIEVED volume (test bench and verdict skip it): none expected to move.
- **Tie of the margin reuse** (found by the first N3 of the evening, 43.3 min, 419 passed outside the snapshots):
  mission_veille500 CONE_D2 `limited_by` flipped "F2 energy" -> "ship energy" (two places), not from the fix above:
  the two constraints are reached within 1e-11, the strict comparison of margin._fill chose by the rounding of the
  machine (the second machine had refrozen "F2 energy" this morning). Decision (user, option b): constraints reached
  together within TIE_REL = 1e-9 (relative) name the limit by the first declared (ship energy before the faces'
  resources), the step still the smallest (values unchanged); in V6.53.8; test
  test_margin_fill_tie_names_the_first_declared_constraint. N3 run again since _fill serves every mission.

### Phase 6, 9 December 2026 (night): tracks live outside the search volumes, domain of interest (decisions only)

User's finding: the model kept every track inside the search volume that formed it (radar/track/tracking.py spreads a
volume's track budget over its faces and scan angles like its search positions, at its range brackets, with its
environment). A search volume says where tracks FORM, not where they live. Decisions of the user:
1. **Domain of interest (DI)**: one global volume where tracks may live (no use tracking at huge ranges for a
   prohibitive cost). First version: a sphere around the ship, its radius set by the user in the radar configuration.
2. **Track parameters**: neither those of the volume that formed the track (a near, fast-refresh volume would ask
   untenable rates further out) nor those of the volume crossed (a track may be in the DI and in no volume). To come
   (the user frames it): parameters common to all volumes, a function of the threat the object poses (supposed class,
   kinematics, ...), a mathematical score of the track. (Note: only radar characterisation and kinematics, never
   identity: radar-no-identity rule; the CMS adds behaviour.)
3. **End of a track**: dropped when it leaves the DI by default; plus an automatic cut-off for objects too costly to
   track (e.g. a very small object at the edge of the DI) or of very low threat.
4. **Resources**: several options to study; proposed: each new track allocated dynamically, from the unused resources
   (no reallocation allowed) or by degrading the search.
5. **When**: now, before going on with RMPv2: a large model change whose viability must be checked in every method
   of calculation (exact, fast estimate, recalibrated real time, ...).
6. **Role of the exact calculation** (user, same evening): the final gameplay is: the user defines the scenario and
   the radar configuration, then runs the scenario; the radar model with that configuration decides what the radar
   sees of Truth and shows it to the player. The exact calculation computes a "slice" of exactness at a moment the
   player wants to analyse: its inputs at T = x are the results at T = x-1 of the real-time approximate radar model
   (its tracks, ...), a real situation, never a supposed one (a supposed track population proposed for the exact
   plan: rejected).
7. **The exact slice** (user, same evening): Q1 its input is the radar's own estimate (track file: estimated
   positions, velocities, scores), Truth only on the oracle side; Q2 a complete verdict at that instant (the search
   planned again under the tracks' load, the revisits actually held); Q3 the operator's peak `n_targets` per volume
   kept for now (sizing check of the preparation).
8. **Threat score, structure (DI-2c)** (user, same evening): inputs = the user's list (supposed characterisation,
   relative velocity, passing distance, operator / CMS classification) plus all the additions (time to the closest
   approach, uncertainty of the passing distance, manoeuvre, separation, jamming emitted, confidence of the
   characterisation, designation and kill assessment, hostile origin); score S = weighted geometric mean of
   capability C, intent I and opportunity O with floors, overrides (designated S = 1, kill assessment, friendly cap);
   **10 threat levels** with a hysteresis, each its track parameter set; cut-off cost > kappa x S (plus S < s_drop
   for t_drop, protected levels). Detail: Tracking_domain_specification.md section 3 bis.
9. **Threat score, values group 1 (DI-2d)** (user, same evening, as proposed): w_c debris 0.10, decoy 0.10,
   generic 0.30, ST 0.30, ship 0.50, RV 1.00; lam 0.5, p_min 0.20; w_id friendly 0.05, neutral 0.05, pending 0.40,
   unknown 0.50, suspect 0.75, hostile 1.00; the 10 levels: L0 and L9 set by hand, the others interpolated
   (geometric for periods and accuracies), each editable.
10. **Threat model, every remaining value** (user, same evening: "apply every suggestion, on every step of the
   threat model; we aim at the MVP and refine afterwards on complete scenarios"): cues (manoeuvre z0 3 / z1 6 / b 0.6,
   jamming b 0.8, separation tau 60 s / b 0.5, hostile origin b 0.7), kinematics (D0 50 km, T0 300 s, k_sig 2,
   rho_open 0.2), assembly (exponents 1/3, floors 0.05, s_ka 0.8, s_friend 0.1 unless d* < 1 km), levels (thresholds
   k/10, hysteresis 0.03, L9 0.5 s / 0.1 deg / 5 m / 2 m/s / 0.95, L0 20 s / 1.0 deg / 200 m / 50 m/s / 0.80, between
   geometric / linear, rank in P3 = level), cut-offs (kappa 0.05 on max(Ku time, energy) of the face, s_drop 0.1 for
   30 s, L8 / L9 / designated protected). All [D], first values: measured and refined after the MVP.
11. **Domain of interest radius (DI-3a)** (user, same evening): a mission parameter, a user option of the mission
   file (`global.di_radius_km`, mission settings of the GUI), default in `[tool.mission_defaults]` (3000 km [D]).
12. **DI-3c to DI-3h** (user, same evening, as proposed): dynamic allocation order (unused resources, degraded
   search P5 then P4 never P1, then cut the worst cost / S); the exact slice from a state file at T = x-1 with a
   complete verdict; one track list in every method; brackets replaced by `n_targets_peak` and `peak_level` (L6),
   missions migrated at loading; slice tested on track files of the tests before R3; MODEL_VERSION 6.54.0, N3 after
   DI-4d and at DI-4h. Detail: Tracking_domain_specification.md section 3 bis.
13. **DI-4a coded** (9 December 2026): `cms/threat.py` (TrackView of a track estimate, capability, intent with
   the cues, opportunity at the closest approach, score with floors and overrides, levels with hysteresis), every
   value in `[threat]`, `[threat.class_weight]`, `[threat.identity_weight]` of `radar_system.toml` (status D);
   tests/test_threat.py (6 passed) and the parameter coverage test (passed). Not used by the model yet (DI-4d).
   Progress page: the whole project since step 0.1 (phases 0 to 6 from the roadmap), the path to the MVP and what
   comes after it (user).
14. **DI-4b coded** (9 December 2026): `[threat.level_L0]` and `[threat.level_L9]` (period, angular zone,
   range and radial-velocity accuracies, Pd of an update), `threat.level_params(k)` (geometric interpolation, linear
   for the Pd, a level edited by its own section `[threat.level_Lk]`, rank in P3 = the level); the DI radius
   `global.di_radius_km` (optional mission key, default `[tool.mission_defaults] di_radius_km` 3000 km),
   `threat.di_radius_km(mission)`, checked > 0 by `mission.validate_global`. Tests 9 passed in tests/test_threat.py
   and the parameter coverage test. No existing mission uses the key: no snapshot change expected.
15. **DI-4c coded** (9 December 2026): `threat.in_domain` (sphere of radius di_radius_km on the ship),
   `protected` (designated or level >= `protected_from_level` 8), `low_since` (start of a run with S < s_drop),
   `cut_reason` (out of the domain always; else protected kept; cost > kappa x S; S < s_drop for t_drop_s),
   `cost_per_threat` (cut order when resources lack); `kappa`, `s_drop`, `t_drop_s`, `protected_from_level` in
   `[threat]`. tests/test_threat.py 10 passed, parameter coverage passed.
16. **DI-4d framing** (user, same evening, as proposed): sizing class = smallest RCS among the plausible
   classes; Ku frequency = the origin volume's; each track priced as a small virtual volume by the existing code;
   peak sizing check = n_targets_peak at peak_level L6 over one bracket; cut d1 / d2 / d3, N3, V6.54.0
   (Tracking_domain_specification.md section 3 ter).
17. **DI-4d1 coded** (9 December 2026): `radar/track/trackfile.py`: track file `radar-tracks/1` (the radar's estimate at
   one instant, origin volume, position / velocity in the ship frame, class probabilities, threat cues, level so
   far), `validate_tracks`, `track_view`, `sizing_class`, `direction`, `virtual_volume`, `track_cost` (the load of
   one track on its face per second at its level, by `_track_update` of the volume budget). tests/test_trackfile.py
   4 passed. Measured: about 15 s per track, 90 % in `TrackState` (steady filter state, `steady_pd`, existing code):
   speed decision asked to the user before d2.
18. **Speed of the track cost** (user, 9 December 2026, option a): kept as it is for the MVP, the tracks of a
   slice spread over processes like the volume budget; option b (faster `steady_pd`, same values) noted for the
   refinement after the MVP; option c (cache on a rounded range) not taken.
19. **DI-4d2 coded** (9 December 2026, autonomous run asked by the user up to the end of DI-4f; choices marked
   [D] for the user's review): volume keys `n_targets_peak` (default 0 = no tracking) and `peak_level` (default
   `[threat] peak_level` 6), optional `p_discrimination` and `track_rr_min_s`; `mission.peak_bracket` (one bracket
   from the shortest range of interest to the range, the level's parameters, marked `_peak`, never saved);
   `migrate_tracking` at loading (mission files and work files): n_targets_peak = sum of the former brackets'
   tracks [D], largest p_discrimination [D], shortest rr_min_s capped at the level's period [D];
   `normalise_tracking` also at the start of `optimizer.run` (in place, the consumers read the same); a volume
   built in code with explicit brackets and no n_targets_peak is left as it is (unit tests of the bracket
   machinery). `tracking.budget` reads the mission key `_track_file` (the slice): `track_file_loads` prices every
   track at its level of now (score, hysteresis on its level so far) at its origin volume's chosen Ku frequency,
   tracks over processes (option a), applies `threat.cut_reason`, adds the kept tracks' energy, Ku time and heat
   to their faces (`track_file_energy`, `track_file_ku_time`, report `track_file`). The Ku frequency / confirmation
   choice is made without the tracks [D]. tests/test_trackfile.py 7 passed; the snapshots of the missions with
   brackets will move (N3 at DI-4h).
20. **DI-4d3 coded** (9 December 2026): the scheduler gives every kept track of the track file a P3 update class
   on its face, priority (3, (n-1-level)/n) (the higher level first, all before the burn-through P3') [D]; the
   margin reuse, the allocation and the verdict read the face totals, which hold the tracks (the margin reuse
   speeds up the brackets only, the tracks of the file keep their level's period [D]); the Monte-Carlo verifies the
   brackets only, a track of the file keeps the loss probability of its `_track_update` [D]. The N3 and
   MODEL_VERSION 6.54.0 are moved to DI-4h (one N3 for the whole of DI-4, the user's OK asked then).
21. **DI-4e coded** (9 December 2026): `radar/track/exact_slice.exact_slice(mission, track_doc, plan=None)`: (1) every
   track priced at its level of now (`tracking.track_file_loads`); (2) `admit`: protected first, then the higher
   level, then the lower cost / S; a track takes what the plan in force leaves under the load ceiling (energy drawn
   through the power chain over the face's cap, Ku time); beyond, admitted if protected or if realloc_mode is
   PRIO_TRACK (the search degraded by the allocation rule), else cut for lack of resources [D: 'reallocation
   allowed' read as PRIO_TRACK]; (3) `optimizer.run` with `_track_file` (costs reused, the cut tracks marked),
   the allocation rule with a demand per kept track (tier P3 by level when it may degrade the search, else after
   P4: `P4' track Lk (after the search)`), the scheduler, and `validation.verdict` with one row per track (held OK;
   dropped by the policy OK; cut for resources DEGRADED, NOK when protected; beyond the Ku reach ALERT). A track
   still partly served by the rule is reported (`tracks_partly_served`, no further cut [D]). An unreachable track
   is reported unreachable, not too costly. tests/test_trackfile.py 11 passed.
22. **DI-4f coded** (9 December 2026): the fast estimate prices a track of the track file by
   `cost_estimate.fast_track_cost`: the exact update of the slice (`tracking._track_update`) under a cold sky, no
   clutter nor jammer, on a table filled as the tracks come (scan angle rounded up on 1 deg, range on 2 %, the
   filter's steady state shared on 25 % of range) [D]. Measured on eight tracks of mission_example (6 classes,
   levels 2-9): 1.00 to 1.21 x the exact cost (prudent); first call of a cell 0.4-12 s, then a few ms. The
   simpler look of the volume brackets' estimate (acceleration zero, no pointing law) was measured first and
   refused: 0.06 to 1.0 x the exact cost (median 0.49), no constant factor holds. `track_file_demands`: the same
   score, level, cut-offs and tiers as the slice; mission key `_track_file` of the global settings (`g`) carried
   to the live rule and its cache; the tracks of the file stay in the nominal view (a load), the brackets remain
   the peak; `live_allocation` reports `track_file` (each track's fast cost and cut-off). The volumes with
   n_targets_peak get their peak bracket in the fast estimate (`_with_peak`), so the cost profiles (their key
   holds the brackets) follow the peak level. Also (both methods) a level whose period and accuracies the filter
   cannot hold for the sizing class (an RV at L2 measured infeasible) is served at the first higher level that
   holds them (`level_served`) [D]. Not done for the MVP: the recalibration of the fast estimate on the slice per
   face (DI-3e). tests/test_trackfile.py 14 passed.
23. **Infeasible level** (user, 9 December 2026, option 1): a level whose period and accuracies the filter cannot
   hold for the sizing class (an RV, 10 g, at L2: 3.8 km of unknown manoeuvre in 8.8 s against a zone sigma of
   2.1 km at 800 km) is served at the first higher level that holds it (`level_served`), for the MVP; the longest
   tenable period at the level's accuracies (option 2) or a floor level per class (option 3) to see at the
   refinement, with a faster steady_pd.
24. **DI-4g coded** (9 December 2026): the Volume window's AT range-bracket table replaced by two fields,
   'Tracks at the peak' (n_targets_peak) and 'Peak level' (L0-L9, the level's parameters in its tooltip and below,
   peak_level stored only when it differs from the parameter file), the derived bracket refreshed at each change;
   the mission settings gain 'Domain of interest (km)' (global.di_radius_km, stored only when it differs from the
   default). The former missions are converted at loading; the files on disk (test missions, user scenarios) are
   not rewritten [D]: they take the new format when saved. p_discrimination / track_rr_min_s stay file keys
   (shown under the fields when set). The results tab reads the derived bracket as before. Checked offscreen on
   mission_synthetic_mix (KV: 5 + 3 tracks -> 8 at L6; L9 -> period 0.5 s; saved without the derived bracket,
   reloaded valid).
25. **Sincerisation pass** (user, 9 December 2026): the fidelity of the models against the exact calculation
   (real-time engine, fast estimate, tracks outside the search volumes, sky / clutter / jammers) is checked in one
   large pass after R1, to make sure everything runs as expected; no separate measurement before (tracker phase
   SINC). Known open points for it: engine tracking never compared with the plan; the fast track cost measured
   under a cold sky only, mostly on tracks inside their volume (1.00-1.21 x exact).
26. **R5-min framed** (user, 9 December 2026, all as proposed: RMPv2_specification.md section 10, M1-M10): a Radar
   layer in the Scenario Editor's ship view and a launcher RMPv2.bat; the fixed Pmiss plan; the fast engine played
   per frame in a worker thread; speeds capped at x100, slow-down shown (x asked / x achieved); views Truth / Radar
   / Both; one fading dot per detection (5 s), true and false alike; per-face counters; seek restarts the engine;
   order DI-4h, R1 h, SINC, then R5-min coded.
27. **Peak of tracks in the exact slice: the remaining reserve only** (user, 9 December 2026, option b): with a
   track file, a volume's peak counts max(0, n_targets_peak - live tracks of the file born in this volume) at
   peak_level, on the volume's faces; the real tracks are priced on the face that really sees them. Before: the
   whole peak added to the file's tracks (a live track counted twice). Coded 9 December 2026 (DI-4j): live = the
   tracks of the file without _cut (a track cut by the admission gives its place back) [D].
28. **R1 closed** (9 December 2026): the look engine (R1 a-g, B1, C-1..C-4) tested (tests/test_loop.py, 18 passed),
   its values in [tool.loop] (seed 1, play_step_s 0.05 s, snr_table_tol_db 0.5 dB, status V since 7 December);
   the engine has no tracking yet (R3) and its tracking load is not compared with the plan: left to SINC-b.
   Next: the sincerisation pass SINC (framing SINC-a with the user), then R5-min.
29. **SINC framed** (user, 10 December 2026, SINC-a accepted as proposed with the three additions: tolerances in
   the parameter file, the measured gap and margin reported, a floor and a tightening price per model):
   Sincerisation_specification.md; models S1-S6, witness cases (9 test missions, TEST_MOON_RV_ATTACK with 3 slices,
   TEST_MOON_VELOCITY_FRAME), tolerances [tool.sinc] (face 10 %, volume 15 %, track 20 %, track sum 10 %, probabilities
   0.03, false alarms 3 sigma / 10 %, slice identity 1e-9), all D; work in autonomy up to SINC-d with frequent
   pushed saves. New task SINC-c2 (engine statistics vs Monte-Carlo).
30. **SINC measured** (10 December 2026, autonomy, tools/sinc, Sincerisation_report.md): within tolerance the engine
   (x1.000, tracks of a file +0.03 %), the exact slice, the engine's draws, the look tables, the fast estimate on
   mission_example and TEST_MOON_VELOCITY_FRAME. Out of tolerance, seven findings for SINC-d: D1 raw fast estimate -10..-29 %
   on several missions (recalibrated within 8 %), D2 sky noise in the fast estimate, D3 saturated mission spread
   evenly by the estimate, D4 jammer and clutter ignored by the fast track cost, D5 sky noise ignored by it, D6 short
   range exact track cost not monotonic, D7 the exact plan counts a relieved volume's false alarms again.
31. **SINC-d analysed** (10 December 2026, autonomy asked by the user: "from D1 to D7, with the recommendations each
   time"): causes found for the seven findings, nothing coded, each fix the user's call (Sincerisation_specification.md
   section 7, tools/sinc/d_findings.py). D1 / D2: the fast estimate's instant profiles lack the exact's step 5.2 eclipse
   coupling (with the exact's rho every volume within -0.1 .. +4 %). D3: a saturated mission, the estimate is the rule
   without the re-planning R3c (DEGRADED against NOK). D4 / D5: the fast track cost lacks the self-protection jammer
   and the sky T_sys of the track's direction (each the only term where it acts; clutter without effect on these
   tracks). D6: the fast cost's filter state on a range rounded up is not prudent (state at its own range: +0.4 ..
   +7.2 %); the exact's spikes are level thresholds (the first tenable level served, decision 23, can cost 16 x L9).
   D7: tracking.budget counts a relieved volume's false alarms over its whole extent (arbiter change).
32. **SINC-d corrections applied** (user, 10 December 2026: "apply every recommendation, D1 to D7, with frequent
   saves"; model V6.55.0, Sincerisation_specification.md section 8): D7 the exact budget counts a relieved volume's
   false alarms from its own planned positions (tracking.fa_scale), the fast estimate's confirmation of a volume
   relieved in part likewise; D6 decision 23 revisited: a track is served at the CHEAPEST level at or above its level
   that the filter holds and a look reaches (exact and fast; S02 of mission_example now monotonic in range); the fast
   track cost's filter state on a range rounded DOWN by 1.02 [D] (1.05 gave +28.7 %, the track's own range +13 % at
   most), its look with the T_sys of the track's direction rounded up 0.25 dB [D] and the origin volume's jammer,
   exclusions and deception (D4-D5), clutter still out (no effect measured); D1-D2 the fast estimate's instant profiles
   planned with the eclipse of the common S slots, rounded up on tool.cost_profile.eclipse_rho_step 0.01 [D], the last
   exact run's (scheduler.slots.S, kept with the calibration) else the estimate's own S slot share (a second pass);
   D3 a non-OK live estimate marked 'indicative' (load status and tooltip), S2 judges a saturated mission by its
   verdict, and every face gap against tool.sinc.face_abs_floor 0.01 of the face resource too [D]. The N3 and the
   refreeze wait for the user's OK.

### Phase 6, 12 December 2026: confirmations as pulse trains, revisit played, margin reuse played

- **Confirmation looks as pulse trains** (the user): the S touch is a train of the search's pulses (as many as its
  margin asks), the Ku1 / Ku7 looks trains of the plan's Ku waveform; a look is deaf to its own echo only during its
  pulses (`radar/loop/confirm.py` `_train`, `_lost`). A 0.3 ms continuous touch was blind out to about 45 km: on TEST_MOON_RV_ATTACK
  the close objects (4-33 km) were never confirmed (189 true plots rejected, now 7 at 1.7-2.6 km and two range-limit
  misses).
- **Confirmation numbers continue across a change of plan**, and the confirmed plots' memory (E15) is kept across it.
- **Player**: speed x0.1, a data block per plot, rejected plots shown `tool.loop.rejected_persist_s` = 1 s (V), the
  changes of plan on the timeline in their own colour, a fixed 30 deg field of view.
- **The volumes in the Player** carry three lines: the RR asked, the figures the plan played now achieves (as in the
  mission preparation, `ui/suite/results_tab.achieved_of`), and the **revisit played**: per place of the scan (the
  lattice shifts of one scan share it, `FastScheduler.revisit_keys`) the time between two search looks on it, median
  and percentile `tool.loop.played_rr_percentile` = 99 (V; the maximum made a volume red for a few skipped looks) over
  `tool.loop.played_rr_window_s` = 10 s (D); green when the p99 holds the RR asked; a volume relieved in full shows
  "played by ...".
- **The margin reuse is played** (the user, option a): the play scanned at the RR asked (2 s on TEST_MOON_RV_ATTACK) while the plan
  announced its reuse (1 s). `radar/loop/plan.played` applies rule R1 to a copy of each plan (RR / g, time fraction x g,
  Pfa per cell / g, false alarms per revisit / g; its look tables cached apart, `*.tables.reuse.pkl`). TEST_MOON_RV_ATTACK: RR
  played 1.0 s, looks x2, true detections 1 574 -> 3 036, false alarms 5 291 -> 5 250 (frozen per second), true plots
  confirmed 344 -> 453.
- **Saturation** (the user): in the MVP a saturation is non-nominal and the play may differ from the verdict (seen on
  the revisit played); a re-planning triggered by the saturation is V7 (Roadmap, open points). Tracking stays in the
  MVP.
- **3D view options** (the user): grouped by category (Objects, Ship, Radar, Environment, UI; the ship and orbital
  views' own switches last in each one); renamed ("Display tactical symbology", "Display object datablocks", "Display
  object trails" with "Trails persistence", "Allow close object grouping", "Display event marks in 3D view", "Display
  Z axis on all objects", "Display ship axes", "Display responsibility zones", "Display radar arrays axes", "Display
  radar volumes", "Enable 2D plane range projection", "Display radar beams", "Display radar plot datablocks",
  "Display skybox", "Display celestial object labels", "Display celestial objects", "Display orbits of all celestial
  objects", "Display planned trajectory"); the constellations removed (the mission preparation's too); the volumes'
  labels go with "Display radar volumes", no longer with the objects' datablocks; responsibility zones off: each
  volume drawn whole, in transparent grey, not split by face (on at start in the three profiles); the radar's Beams
  and Data in the options, category Radar (Truth / Radar / Both stays in the playback bar). The orbital view kept its
  camera on a change Truth / Radar / Both (its first framing, left pending with no object drawn, reset it).
- **Tests**: the engines' tests compare the looks before the end of the run (the fast engine also gives the last looks
  of a dwell started before it, seen since this test plan's search is played at 1 s, g = 30); the battery test_loop /
  test_sim / test_rules / test_pointing takes about 17 min (was 2), accepted by the user.

### Phase 6, 12 December 2026 (evening): the radar volumes in 3D, celestial objects, Player fluidity

- **Radar volumes, array responsibility zones off** ("Display array responsibility zones", off at start in the three
  profiles): each volume drawn whole, the part some face scans cut once on the union coverage
  (`radar/rf/geometry._covered_whole`, seam tolerance 0.05 deg), its dead cone left out, in transparent grey, shaded
  uniformly (`tool.display.sim_volume_ambient` = 1, `sim_volume_diffuse` = 0, [D]: any light from a direction shaded
  the cap and the cone apart, the rim showed as a disc). Its lines, in one line style (`sim_volume_silhouette_px` =
  1.5, `sim_volume_silhouette_color` = #c8ccd4, [D]): its **limits**, the edges where the whole surface folds by more
  than `sim_volume_edge_deg` = 30 deg [D] (the cap's rim, the blind range, the sector's and the dead cone's edges; the
  outline the meshes gave missed some), with the zones on too (taken on the whole volume: the walls between the faces'
  parts are not limits); and, zones off, its **silhouette** seen from the camera (`vtkPolyDataSilhouette`, on the
  volume decimated to 8 000 triangles: 200 000 took 18 ms a camera move). The range gauge keeps no line.
- **"Display radar volume datablocks"**: the volumes' datablocks on their own switch (category Ship).
- **Celestial objects** (ship and orbital views): the central body, the body it turns about, the bodies turning about
  it and the Sun, nothing else (TEST_MOON_RV_ATTACK: the Moon, the Earth, the Sun); the global view keeps every body. Cost: the
  range rings' occlusion tests only the bodies nearer than the rings, a body under the mark size is a dot (its sphere
  neither turned nor placed): TEST_MOON_RV_ATTACK, ship view, frame 14.0 -> 9.3 ms with them (6.5 without). A camera move kept
  them placed (they were hidden by it).
- **Player fluidity**: freezes of 5-6 s every 17 s at x1 came from the volumes' lines made on the main thread at each
  rebuild (a rebuild follows a turn of the volume's frame past 0.5 deg); now the meshes of a rebuild and their lines'
  sources are made in a worker thread (VTK lets the main thread run; points merged by `vtkStaticCleanPolyData`, 0.4 s
  instead of 2 s), the volumes turned meanwhile, then drawn at the instant built and turned to t. TEST_MOON_RV_ATTACK, 40 s at
  x1: worst frame 351 -> 66 ms, no frame without its lines. The range gauge and the played view are still built at
  once (their allocation).
- **Playback**: x1 at start (was x10); a resume after a pause no longer restarts the radar engine (its plots
  emptied): restarted only when the instant shown moved during the pause. The frame rate stays capped at
  `tool.display.sim_fps` = 60 (120 tried by the user, back to 60).


### Phase 6, 12 December 2026 (night): mission preparation details, surface gate, Player display speed, cooling (V6.56.0)

- **Mission preparation** (the user): Calculate at the left end of the playback row under the 3D view; no frame round
  the left column, its width fitted to its content; Enter validates a field of the volume window without closing it;
  a right click on a row of the mission plans list deletes that set (after confirmation; refused during a calculation
  or on a locked mission); a click on a volume's check box shows or hides it without opening its window; the 3D
  volumes' limits clean along a body's horizon and the dead cone (cut lines refined to 0.25 deg, folds over 30 deg).
- **Surface gate** (the user): a look's range cells stop at the first body's surface along its axis minus the
  volume's surface guard (`radar/loop/ground.py`, both engines): its false alarms drawn out to there, their mean count in
  proportion, its beam drawn to there. The bodies' surfaces come from the scenario's sky, precomputed once over the
  run every `tool.loop.ground_sky_step_s` = 1 s [D]. S02 widened past the Moon: false alarms beyond the surface 96 -> 0.
- **Player**: option "Hide false alarms" (category Radar, on at start): only the confirmed plots drawn. Global view:
  the ship view's rule for the celestial bodies (reference body, its parent, its children, the Sun); the orbits
  option unchanged (restricting it too is an open question to the user).
- **Player display speed** (the user: "where does the display's time go"; points 2 to 6 then 1 of the list made):
  the player's lock taken step by step (the display's reads waited up to 350 ms at x100); the range rings drawn again
  only when the camera, the window, the UI size or a body that may hide them changes; the free falls propagated again
  at most every 0.2 s of wall time [V] or at a burn (velocity off by 1 m/s [V]), read in between within 0.1 m; beams
  capped at `tool.loop.beam_max_per_frame` = 300 a frame [V] (median 1 690 at x100), their cones' topology kept.
  Point 1: **the radar engine in a process of its own** (`ui/suite/radar_process.py`: the setup, the engine and its
  clock, the re-planning, the drift meter), no longer a thread sharing the display's interpreter; after each turn it
  sends what changed and the display keeps a copy (`ui.suite.radar_layer._Mirror`) read with the player's own rules
  (`radar.loop.player.plots_shown`, `conf_selected`, `conf_cones`, `conf_looks_of`, `beams_started`); the process stops
  with the window, at the exit, or when the display's process is gone. TEST_MOON_RV_ATTACK, ship view: x1 60 fps; x10 22 -> 45
  fps; x100 11-18 -> 40 fps and speed achieved 7-10 -> 17 (the engine is now the limit). test_loop, test_rules and
  test_sim passed; tag `avant-moteur-processus-2026-12-12` before point 1.
- **Power available** (the user): the ship's electrical system can give up to 150 MWe. A sweep of the test missions at
  several power levels was stopped by the user: the missions built are not representative of the radar's task panel;
  the limit to state is physical (what the arrays and their supply take, what heat can be removed). Per face the TRM
  supply caps the intake at about 18 MW (bus 19-19.5 MW, heat 5.6-7.5 MW): about 78 MWe and 34 MW of heat for the four
  faces. The radar's electrical budget stays 8 MW (no change of the power values, user).
- **Cooling, model V6.56.0** (the user: "with 150 MWe on the ship the radar will probably be limited by its cooling";
  setting: The Lunar War, "Lunar What? #02 - What's in a Warship": closed-cycle radiators and heat pumps, open-cycle
  cooling by the propellant during the burns, nothing on heat storage). The coolant is kept (2.5 kJ/(kg K), 0.8 kg/L,
  3 000 W/(m2 K)); every other value set for a credible 2050 system, all accepted by the user:
  - loops 35 -> 55 C (inlet 35, rise 20 K; were 20 C and 10 K); plate-fluid dT max 30 K (plate <= 85 C, admissible
    flux 90 W/cm2, 11.9 MW a face; was 40 K);
  - a face's capacity is the least of the plate's flux and its loop's flow: `face_loop_flow_l_s` = 200 L/s -> 8.0 MW
    (29 cm pipes at 3 m/s; the worst face dissipates about 7.5 MW); loop volume 2 500 L (plate 26, manifolds 150,
    two 15 m risers 2 000, exchanger 300; was 50 L, inconsistent with the flow): inertia 5.1 MJ/K, burst buffer 51 MJ
    (was 1.9);
  - a backend loop per face (`backend_loop_flow_l_s` = 31 L/s, 1.24 MW) carries the PSU and distribution losses and the
    beamforming, processing and control (no longer on the face loop); a face's heat load is the worse of its two loops;
    the ship total is the face loops plus the backend loops;
  - pumps 1 % of the heat (was 2 %: 200 L/s at 2-3 bar, efficiency 0.6, 67-100 kW for 8 MW);
  - ship heat rejection for the radar 35 MW (was 8), **to be confirmed with the game's life support / engineering
    developer**: about 30 000 m2 of two-sided radiator at 55 C (17 000 m2 at 150 C with about 20 MW of heat pump work);
  - receive front end at the face loop's mean fluid + `thermal.lna_fluid_dt_k` = 5 K (50 C, was 320 K entered), the
    LNA's noise temperature scaled from `lna_nf_ref_k` = 320 K; fixed per configuration, not followed with the load
    (the user): T_sys cold sky S 144.5 -> 145.8 K, Ku 230.8 -> 233.0 K (+0.04 dB); junction at most about 88 C (was 63).
  - Not done (the user): no phase-change heat store ("we will come back to it if needed"), no open cycle for now.
  - Validated, next (phase 2): the heat followed in time during the play, search shed (P5 then P4) when the buffer is
    spent; to be framed with the user before coding.
  - With the radar's 8 MW, the heat cannot bind today. The frozen references change (the noise temperature): N3
    refreeze needed.

### Phase 6, 12 December 2026 (late night): power from the ship, the 2050 transmit set (V6.57.0), heat in the play

- **Power** (the user: "the ship has 150 MWe; the radar may take more than 8 MW if its supply and distribution chain
  carries it"; then "how much can a face draw at most? Use it as the face's limit"): a face's limit is its maximum draw,
  derived (`radar_model.face_max_draw_w`: every TRM of both bands at its continuous supply, the always-on consumption
  and the pumps, through the PSU and the distribution); `power.face_feeder_max_mw` removed. The radar's pool
  `power.ship_elec_total_mw` = 4 x that maximum, the reference allocation `power.face_elec_mw` = the maximum (the search
  optimiser weighs energy against time with it).
- **Credibility of the values** (the user asked whether these powers were credible for 2050, then for the list of the
  power and heat specifications with their optimistic / neutral / pessimistic standing): the transmit side was
  optimistic almost everywhere (2 kW peak per S TRM, PAE 0.80 / 0.65, duty 0.65, supply sized for it), giving 19.35 MW
  a face and 77 MW for the radar; the cooling side mostly neutral. A neutral set and an optimistic but credible set were
  proposed; **the user chose the optimistic but credible set** ("big progress, no monstrous breakthrough"), applied
  as model V6.57.0:
  - S TRM 1 000 W peak (was 2 000; today ~100-300 W), PAE 0.75 (0.80), edge 0.3 us (0.2), duty slope 0.07 (0.05),
    duty ceiling 0.45 (0.65), supply 600 W (1 700), buffer 13.5 J (25: pulses of 2 ms kept);
  - Ku TRM 50 W (75), PAE 0.58 (0.65), edge 0.2 us (0.1), slope 0.10 (0.08), duty 0.45 (0.65), supply 40 W (80),
    buffer 0.9 J (1.2);
  - ADC 0.2 W (0.1), distribution 0.993 (0.995); coolant 2.4 kJ/(kg K) (2.5), h 2 800 W/(m2 K) (3 000), micro-channel
    factor 9 (10), Tj max 215 C (225);
  - derived: a face draws at most 8.48 MW, the radar 33.9 MW (of the ship's 150 MWe); peak draw of a full-power look
    6.5 MW in S, 10.6 MW in Ku; worst heat 2.9 MW per face loop, 0.53 MW per backend loop, 13.6 MW for the radar;
  - cooling resized on that worst heat + 25 %: face loop 95 L/s (3.65 MW, 20 cm pipes), 1 250 L (buffer 25 MJ),
    backend 17 L/s (0.65 MW), ship rejection 15 MW (to confirm with the ship's life support / engineering design);
  - **the radar is limited by its modules** (peak power, sustainable duty), neither by the ship's power nor by its
    cooling. First-order range factors (energy^(1/4)): an S look x 0.84, a Ku look x 0.90, the S search at full mean
    power x 0.77; some volumes may become short: the frozen references, the cost table and the mission plans of RV
    test are to be computed again (N3).
- **Heat followed in the play** (phase 2, validated values): `radar/loop/schedule.FaceThermal`, on a fixed grid
  `tool.loop.thermal_step_s` = 0.5 s [D] (the same for both engines whatever their scheduling rounds; the fast engine's
  look-ahead snapshot carries it): heat of the transmissions started in the step + always-on - removal (the least of the
  face's capacity and a quarter of the ship's rejection). Above `thermal.shed_p5_frac` 0.8 of the buffer a face sheds P5
  (its search volumes' period x g, the margin reuse undone; `radar.loop.plan.played` marks g), above `shed_p4_frac` 0.9 P4
  too (its tier-4 search sources release nothing, then resume at the grid instant where they stopped, the scan where
  it stopped), under `shed_resume_frac` 0.7 the shedding stops; P0-P3 never shed, an overheat alert above the buffer.
  Player: a "heat buffer" line in the radar data box (per face %, "P5 shed" / "P4 shed", OVERHEAT). Test
  `test_heat_sheds_search_then_resumes_identically` (both schedulers, other steps, snapshot).

### Phase 6, 12 December 2026 (late evening): back to the optimistic transmit values (V6.57.1)

- After the N3 of V6.57.0 (refrozen, 78e0264), the user asked whether the optimiser should not fill the volumes short
  of range while resources remain: it does; the positions short of range are at full power per look (the faces used
  at most 20 % of their time), so the limit is the energy one look can hold (longest pulse, duty, coherence, scan
  loss), not the resources. **The user then switched back to the optimistic values from before the change**
  (model V6.57.1): every value of the 2050 set back to its V6.56.1 value (S 2 kW / Ku 75 W peak, PAE 0.80 / 0.65,
  duty 0.65, supply 1 700 / 80 W, buffer 25 / 1.2 J, ADC 0.1 W, distribution 0.995, coolant 2.5 kJ/(kg K) /
  3 000 W/(m2 K) / x10, Tj 225 C, face loop 200 L/s and 2 500 L, backend 31 L/s, rejection 35 MW). Kept from the same
  day: the face maximum derived (19.35 MW, radar 77.4 MW of the ship's 150 MWe), the heat followed in the play with
  the P5 / P4 shedding, the face cap flag fix, the N3 phases one after the other. Worst continuous heat: 5.7 MW per
  face loop (capacity 8.0), 1.1 MW per backend loop (1.24), 27.1 MW for the radar (35). The 2050 set stays in git
  (025ffb2, 78e0264).

### Phase 6, 12 December 2026 (night): tracking in the play (SK-F), threat levels from the CMS, TWS, L10

- **Threat levels come from the CMS** (user): the radar never decides a threat level; the CMS judges the threat from
  the radar's information (characterisation, probable class, proximity) and the radar only consumes a level per
  track to choose the tracking mode. `cms/threat.py` is CMS logic behind `cms/cms.py`. Provisional CMS
  every 1 s, answer 0.1 s later; a new track starts at L4.
- **TWS for L0-L3** (user): held by the search's S detections; active Ku tracking from L4; a TWS track leaving its
  volume switches to Ku; TWS only if the volume's revisit is at most the level's period, else Ku (B1); the plan
  applies the same rule (C: TWS tracks cost no Ku time).
- **L10** (user): close hostile RVs, as L9 with an update period of 0.1 s, protected; given by the CMS (provisional
  rule: L9, RV plausible, range < 100 km or closest approach < 10 s [D]); removed if too costly.
- **Tracker F1-F12** accepted (Tracking_domain_specification.md section 6): shared manager, CV Kalman, 3 misses /
  2 beamwidths, association gate max(3 sigma, 1 HPBW), DI drop and low-threat cut-off, Player and tests.
- **Known-plot gate** of the confirmation: floor of one S beamwidth (user), with the fast engine's step bound and the
  eclipse test update (the three test_confirm defects), applied after the N3.
- Buffer study (user): S buffer 25 J (2 ms) vs 50 J (4 ms) on a far ship volume, `tools/buffer_compare`, run on the
  other machine.
- **S buffer study** (tools/buffer_compare/results, eight cases run on the other machine): 50 J pays only where 25 J
  stops at 2 ms (5-20 % less average power, a few % of range, the real revisit 1.77 -> 1.44 s in the one case
  bound by S time), no verdict changes; far volumes are mostly single pulses (cheap: 0.04-1.2 % time on air at RR
  120 s); the eclipse by the common S slots dominates both. **User: keep 25 J** (about 270 kg a face saved); **add 2
  and 3 ms to the pulse length grid** (`tool.optimizer.tau_s`; no effect at 25 J, whose longest pulse is already a
  candidate: for a larger buffer later). Noted: the "worst scan" range label is the range at the largest scan angle
  (may exceed the best-scan one), to rename.
- **SK-F coded and tested** (late evening): three defects of the first version fixed (position update linearised at
  the predicted position; the fast engine jumping to a track's event beyond its round; a level raised without
  bringing the update forward); **user: a, b, c with the proposed values**: the Ku confirmation measure opens the
  track, first update 0.2 s after the opening (`tool.loop.track_init_dt_s`), cluster update above 0.25 Ku beamwidth
  of predicted uncertainty (`tool.loop.track_cluster_hpbw`). N3 after the revert (91 min), snapshots refrozen.
- **G framed and accepted** (user, values [D]): G1 radar characterisation from measurements only (S and Ku RCS from
  the measured SNR, last 10 values per band, mean and spread; manoeuvre statistic: normalised innovations over 5
  updates, chi-square 99 %; speed); G2 class probabilities by the CMS (Bayes over the [targets.*] library: RCS,
  fluctuation, manoeuvre, speed; equal priors; floor 0.01; every CMS tick); G3 behaviour by the CMS (manoeuvre cue,
  separation: a track born within 5 km of a tracked one within 10 s, identity unknown by default); G4 display (class
  and probability on the label, probabilities in the data box); G5 tests. Out: length, depolarisation, optics,
  deception verification. Work in small tasks, committed and pushed often (user).
- **Partition beam TX loss drawn blind** (found with G1): the play draws it per look whatever the target's real offset
  (0.5-17.6 dB, median 6.5 dB); the S RCS measure does not correct it (bias about -2 dB at high SNR). **User: a
  weakness to take up in V7** (Roadmap V7 table).
- **Plots at the measured direction** (user, 13 December 2026): the Player drew each plot at the echo's TRUE direction
  (the oracle's offsets), so the S plots sat on the target while the track, fed by the measured angles (noise and
  alignment bias), stood aside. Now each detection carries the direction the radar measured (radar/loop/confirm.py,
  `dir_meas`) and the plot is drawn there; the true direction is never shown in the radar's view.
- **Alignment bias 1.1 -> 0.5 mrad per axis** (user, 13 December 2026): the tile quality and the calibrations on
  targets of opportunity bring it down. Comment: 0.029 deg per axis, 1/60 of the S beamwidth and 1/10 of the Ku one;
  1.4 km of constant track offset at 2000 km (was 3.1 km); credible for a stiff, thermally controlled tile, the floor
  being the S/Ku boresight registration and the drift between calibrations. Touches the confirmation, the tracking
  and the exact calculation (radar/track/tracking.py): N3 and refreeze to run.
- **ST out of the CMS's classes** (user, 13 December 2026): ST (standard target) is a simulation and test object,
  not a class the radar can meet; the CMS never proposes it (`cms.class_excluded` = ["ST"], cms/cms.py
  class_library). It stays in the target library for the missions and the tests.
- **Track snapshots dated** (13 December 2026): each live track carries its instant (`t_s`); the view carries it to
  the instant shown (position along its velocity, ship axes of its instant turned to the shown's).
- **Played mission plan chosen by the operator** (user, 13 December 2026): a right click in the mission plans table
  defines a set as the played one (`sim/mission_plans.set_played`); `current()` takes it while it is valid, else the
  newest valid set.
- **Views** (user, 13 December 2026): the tracks follow the range projection like the objects; the velocity vector is
  the apparent velocity in the ship and orbital views, the relative velocity plus the ship's own in the global view
  (which draws ICRF paths); a track is selectable in every view (its Info: measures and sigmas, measured RCS, CMS
  classes; never Truth); no orbit and no pick of a hidden celestial body in the global view; the Radar Mission
  Preparation opens maximised.
- **Tracks pending until adopted** (user, 13 December 2026): a track is by definition pending as long as neither the
  CMS nor the operator has adopted another identity; unknown is a result of the identification process and is never
  carried by an object that has not been through it. `cms.default_identity` unknown -> pending (no CMS
  identification rule nor operator interface yet). The track, its label and all its plots are drawn in the colour of
  its classification (yellow pending today), no longer by mode and level.
- **Ku plots in the Player** (user, 13 December 2026): each Ku track update is drawn as a plot (measured direction
  and range, ship frame), like the S search plots; its status reads "update of Tn". Radar options: Display radar beams
  (off by default in every view), Display false alarms (was Hide false alarms; off), Display S plots (on), Display S
  plot datablocks (on), Display Ku plots (on), Display Ku plot datablocks (off, [D]).
- **Radar journal version 6**: the detections keep their measured direction (`det.dir_meas`); a version 5 journal is
  read with none.
- **N3 of 13 December 2026** (179 min): 12 failures in the suite, 10 snapshot cases changed (alignment bias, measured
  directions). Two failures were transient (cost table built before cms.class_excluded, MemoryError of the saturation
  table test under load); seven tests out of date (L10 above the score's levels, TWS tracks, hidden bodies, plots at
  the measured direction, journal, the fast engine's look ids) brought up to date; the two document tests wait for the
  TEST_MOON_RV_ATTACK plans (the parameter file changed: no valid plan).
- **For the next session** (user, 13 December 2026): (1) a planner still faster than RULES LIGHT for an approximate
  real-time optimisation, compatible with the final game (no precomputed mission plan: the player's manoeuvres are not
  known in advance); (2) the CMS and the tracking on manoeuvres: the first manoeuvre of OBJ-1 opens several tracks
  (duplicates), and when the original T0 is lost for a T6/7/8 the classification and the work of the CMS and the
  operator on the object are lost: track continuity through a manoeuvre to frame.
- **Mission plans stamped with the parameter values** (user, 13 December 2026): a set computed before a change of
  radar_system.toml is neither played nor taken again ("parameters changed"); the Suite's Mission step reads the
  mission plans the play reads, no longer the single calculation kept at t_nav (Mission_plans_specification.md).
- **3D view options** (user, 13 December 2026): the category Objects renamed "Objects (truth layer)"; in Radar,
  "Track velocity vector" (on) with the duration over which the radar tracks' velocity is extrapolated (30 s at
  start, [D], the former TRACK_LEAD_S), common to every view.
- **Track velocity vector under gravity** (user, 13 December 2026): an unpowered craft follows a curve, not a line;
  the vector is the track's free fall from its estimate (ship state + the track's relative state) under the local
  gravity over the "Track velocity vector" duration, drawn as the objects' orbital velocity vector (global view: ICRF
  path; ship and orbital views: relative to the ship's own free fall, in the view's frame at each instant), with its
  arrowhead. Checked offscreen: an unpowered debris, 600 s, the curve ends on its true position (0.0 km; the straight
  line was 213 km off in the ship view, 4610 km in the global view).
- **Trails** (user, 13 December 2026): the "Trails persistence" row removed, its duration box beside "Display object
  trails" (as for the orbital velocity vector).
- **Radar view: the truth's objects not picked** (user, 13 December 2026, as the hidden bodies): in the Radar view
  (neither Truth nor Both) a click picks OWNSHIP or a radar track, never an object of the truth (nor a multitrack),
  which is not drawn there.
- **R-1 Project layout by segment** (user, 13 December 2026: "séparer ce qui relève de Truth, de la couche RF, du
  CMS, etc., pour éviter que des éléments ne se retrouvent emmêlés"): truth/, radar/ (rf, plan, estimate, track, loop),
  cms/ (cms.py, threat.py), sim/ (orchestration), infra/, ui/ (suite, gui); the truth RCS maps in assets/truth/rcs/.
  Files moved with their history, imports and documentation rewritten, no change of behaviour (the parameter stamp
  unchanged: the mission plans computed stay current). The files pickled before the move still load (infra/legacy.py:
  the former module paths resolve to the new ones); tests/test_segments.py forbids a former path in the code. Next:
  R-2 (the [targets.*] block split into [radar.design_targets.*], [truth.classes.*], [cms.library.*], same values;
  the import rules of the segments tested), then L-1 / L-2 (threat library, comparison of a track to it).
- **Caches in cache/** (user, 13 December 2026: "mettre aussi tous les caches actuellement contenus dans app dans un
  dossier cache dédié"): app/cache/ by segment (infra/paths.py, cache_path): radar/estimate (calibration_cache,
  profile_cache, instant_profile_cache), radar/rf (antenna_cache.json and structure_cache.npz, still tracked; pd/),
  sim (flight_plans, exact_durations.json), ui (orbit_colors.json), tools (exact_compare, viewer), pytest (cache_dir
  of pytest.ini); the folder is git-ignored but for its two tracked files. Left at their place: the mission plans and
  checkpoints (results beside their scenario), the cost table (a derived file), .testmondata (the test selection's
  database, read by tests/run_tests.py), Python's __pycache__.
- **Identity vs characterisation** (user, 13 December 2026): identity = classification = the track's alignment with
  OWNSHIP (pending, suspect, friend, hostile...); characterisation = its type (RV, decoy, ship...), from RCS measures
  and kinetic behaviour, an input of the classification. Each measure goes to one side only (no double counting):
  RCS per band, band ratio, fluctuation, speed caps, speed relative to the launcher (a decoy is slow relative to its
  launcher), observed manoeuvre capability -> characterisation; passing distance to OWNSHIP, time to it, closing speed
  -> opportunity of the threat score (a small passing distance raises the level, which pushes an RV toward hostile);
  a manoeuvre closing on OWNSHIP -> intent (the "rallying" cue replaces the manoeuvre cue). Enough for the MVP (step
  L-2); V7: a ship track that separates weapons (small tracks born next to it) sees its threat raised (Roadmap).
- **Two test tiers** (user, 13 December 2026: "il faut impérativement réduire le volume de tests, qui est d'un facteur
  10 ou 20 le principal frein au développement"): a plain `pytest` runs the fast tier only; the slow tier
  (tests/slow_tests.json: last known duration >= 10 s, 50 tests, rebuilt at the end of every N3; plus
  tests/test_snapshots.py and tests/test_reference.py, whose cases are computed again whenever the code's fingerprint
  changes) runs in the N3 (RADAR_ALL_TESTS=1) and N4 only; a test named on the command line (file::test) always runs.
  Fast tier: 440 of 511 tests, 6.9 min of CPU with the cases warm (about 1.5 min on 6 workers). The giants (the fast
  engine's statistical test 62 min, its equality test 12 min) to shrink next, values with the user. Measured once
  after R-1: 58 min, because the code's fingerprint changed and every case was computed again (hence the case files
  moved to the slow tier).
- **Track velocity vector: a bare curve** (user, 13 December 2026), no arrowhead; **a double-click on a radar track
  centres the view on it and follows it**, as on an object of the truth (user, 13 December 2026); checked offscreen.
- **The two giant tests shortened** (user, 13 December 2026; measured first: the small plan 25 s once, then about
  4 s for an engine's first simulated second and 10 s for each next one, the Python and the fast engine alike on this
  case; the number of false alarms costs nothing): test_fast_engine_draws_statistically_equal 4 seeds of 1 s at Pfa
  0.2 (was 6 of 20 s at 0.05; about 800 false alarms and 2400 detections, a 12 % gap seen at 3 sigma instead of 4 %),
  62 min -> 48 s; test_fast_engine_equals_the_python_engine 2 s / 1 s / 1 s (was 20 / 4 / 3 s), exact equality kept,
  12 min -> 39 s. Both still in the slow tier (> 10 s). Noted: the fast engine is not faster than the Python engine on
  this one-sector case (to look at later).
- **Radar Suite removed (user, 13 December 2026); ui/suite renamed ui/common.** The three apps stay as they are
  (Scenario Editor, Radar Mission Preparation, Radar Mission Player). Deleted: radar_suite.py, Radar Suite.bat, the
  Suite's own modules ui/suite/app.py, window.py, document.py, scenario_layer.py, mission_layer.py (reached only from
  radar_suite.py: import graph from the three entry points, tools/ and tests/), tests/test_suite.py (its rule "the
  shared package never imports ui/gui/ nor an app's entry point" kept in tests/test_segments.py; its document tests
  dropped with the document) and sim/document.playable_doc (split off for the Suite, folded back into playable).
  Kept: every other module of ui/suite/, moved by git mv to ui/common/ (the parts the three apps share), imports and
  path mentions rewritten, no change of behaviour; no Suite launcher or icon existed apart from the .bat. Old pickles:
  infra/legacy.py resolves ui.suite.<module> and the former suite.<module> to ui.common.<module>. Phase G (G0-G6) of
  MVP_progress.toml marked dropped (new state "dropped"). The history above keeps its mentions of ui/suite and of the
  Suite.
- **The tests' numba cache in cache/** (user, 13 December 2026): tests/.numba_cache (292 files, committed by mistake
  in November although meant to be local) moved to cache/tests/numba/<process> (tests/conftest.py), removed from git.

### Phase 6, 13 December 2026: real-time pointing, RT-1 to RT-6 (no mission plan computed in advance)

Asked by the user on 13 December 2026: the pointings must be computed live, since the player may turn the ship or
change its orbit at any time. Framing, measurements and every value in `Realtime_pointing_model.md` (sections 1-7
framing, 8-13 as built).

- **Architecture C, built as A first** (user's go on the recommendation of section 4): a volume library prepared once
  per mission (per-bin waveforms, spacings, Pfa buckets), the geometry, sky, clutter and allocation computed live; a
  background refiner (RULES LIGHT on the worst volumes, RT-8) only if RT-7 shows misses. The mission plans stay an
  analysis tool, no longer what the Player plays by default.
- **RT-1 / RT-2** (volume library, live geometry): the planner refactored bit for bit; 27 / 27 volume-instants
  identical to RULES LIGHT.
- **RT-3** (live sky and surface clutter, `radar/rt/livesky.py`, `radar/rt/surface.py`): the live chain equal to
  RULES LIGHT on the 27 volume-instants (1191 / 1191 bins), nothing taken from a precomputed plan.
- **RT-4** (live allocator `radar/rt/mission.LiveMission`): relief and face rebalancing computed live; #30 background
  sky (the last finished result per volume, its age shown), #31 coarse rise map of a large body (FFT per face and
  band), #36 and #38 validated as proposed; #37 option c (the relief of pairs of volumes in one frame computed in that
  frame, the other pairs in the background like the sky).
- **RT-5** (engine hot update, `FastScheduler.adopt`): the running engine takes a live plan without restart, revisit
  phases kept, face handover per look (skeleton gap A3); #39-#47 validated (four keys status V); the engine draws the
  false alarms per bin of the live plan.
- **RT-6** (triggers and rate cap): the real-time model becomes the Player's default (Tools > Radar model keeps the
  mission plans and RULES LIGHT online as choices), headless `--model realtime`; sky age amber beyond 30 s of scenario,
  pace slowed beyond 60 s (#30); the RT-6 values validated by the user on 14 December 2026.
- Every RT value sits under `tool.display.rt`, outside the values stamp: no MODEL_VERSION change (the V6.58.0 target
  of #22 dropped on 14 December 2026).

### Phase 6, 13 December 2026: track continuity through manoeuvres (TM-1)

Study and decisions in `Track_manoeuvre_study.md` (sections 3-8 measurements and options, 9 TM-1 as coded). Defect
measured on TEST_MOON_RV_ATTACK and TEST_MOON_RV_MANOEUVRE: duplicate and lost tracks on target manoeuvres
(range-gate failures in the S association and the Ku update). Radar data only, no Truth.

- **D1** MVP content: M1 manoeuvre gate + M2 manoeuvre detection + M4 duplicate merge + M3 re-offer before opening
  (TM-1); M5 ownship compensation next (TM-2), M6 split handling with a detected launch (TM-3), M7 (IMM) only if a lag
  is measured.
- **D2-D5**: gate acceleration 98.07 m/s2 (10 g, the RV class), growth capped at 10 s, cluster beyond 0.25 Ku
  beamwidth, manoeuvre test chi-square 99 % per update with the raised noise held 5 s.
- **D6-D9**: merge on a 6-dof chi-square at 99.9 % over 3 CMS cycles, the older track kept (number, level, identity,
  operator work); never merge two tracks updated by two plots of one look; re-offer a confirmed plot to the nearest
  track whose gate holds it before opening a new one.
- **D10-D13**: a lost track coasts (not drawn, no Ku time) for the gate's 10 s and a plot in its gate takes its number
  back; children numbered with a parent link; ownship lever arm and acceleration from the navigation; the Player shows
  MAN and the merges in the data block and the Info.
- **After measuring** (user, 13 December 2026): D8 adjusted and validated, the one-look block lapses after 3 CMS periods
  with no new shared look (a permanent block held two tracks on one RV for 60 s); TM-2 translation option (a):
  compensate the ship's thrust only, with the central body's gravity at the ship from GM and the navigation position.
- **Ku observability**: every Ku look takes its face from the planner's rule (a track 88.7 deg off F0 was updated in
  Ku with a widened beam).

### Phase 6, 13 December 2026: range ambiguity model of the play (option B)

User, 13 December 2026: model the range ambiguity rather than a simple "lost beyond the listening window" gate (a ship
at 1506 km gave clean plots to a 500 km search). Physics, choices and measures in `Range_ambiguity_model.md`.

- **Inside the listening window**: unchanged, bit for bit.
- **Beyond it, in a train of n >= 2 pulses**: the echo folds in the dwell at `R - m c PRI / 2`, integrated over the
  `n - m` pulses that return; lost if it returns while the train transmits or beyond the processed cells; a staggered
  train resolves it (lost beyond the cells).
- **After the train**: a stray echo per pulse, offered to at most 8 search looks of the same face and band listening
  when it returns, through their RX sidelobes; eclipsed by the common slots.
- **Confirmations and Ku track updates** are placed on a predicted range and unfold it: a detected far object stays
  trackable.
- **Values validated** (user, 13 December 2026, status V in `[tool.loop]`): `range_ambiguity` true,
  `ambiguity_min_pulses` 1, `stray_max_looks` 8, `stray_rx_cluster` 0.5; stray echoes offered to search looks only.
  The model acts in the play only (the cost table's fingerprint unchanged).

### Phase 6, 13 December 2026: launch cells panel

Work order `game_ui/Cells_panel_handoff.md`, specification `game_ui/Cells_panel.md` (the [D] values accepted by the
user on 13 December 2026, proportions and colours from the user's prototype image).

- **Display only**: the ship's 128 launch cells (two magazines of 8 packs of 4 x 2 cells, ids `A1` to `P8`) in the
  Player's right column above RADAR STATUS, read from the optional `ship.cells` block of the scenario; no launcher or
  weapon model, nothing read by the radar or the simulation; hooks for a later model (CELLS-MODEL).
- **Loads simplified by the user**: RVs only, one boosted RV per cell (K+) or three stacked RVs (K, the cell in four
  quadrants, three places); a K cell's state shown on its next round's quadrant only; an assigned cell or quadrant in
  dark cyan.
- **Size**: cell side 1.5 x a standard key's height (32 px at HMI SIZE 100 %), the magazines 0.8 cell side apart.
- **Demo scenario dropped**; TEST_MOON_MASS_RAID carries a demo loadout (rows 1-4 K+, rows 5-8 K).

### Phase 6, 13 December 2026 (evening): mission look of the three tools

User's changes, recorded in `game_ui/Rationalised_UI_spec.md` section 13 (13.1 for the narrow screens of 14 December
2026).

- **Section titles** on the panel's top rule, no underline; sub-section titles grey, not bold.
- **Pause menu**: File / Tools / Help off the screen, in a box at the window's centre shown and hidden by Esc (WAITING
  FOR MISSION FILE, else PAUSED - <file>); it does not pause the play; Esc no longer leaves full screen (F11 / Tools).
- **Tools > FPS counter**, off at start.
- **3D view**: view keys stacked, RECENTER VIEW beside GLOBAL VIEW, TAC DISP SIZE (the view's texts and icons) and HMI
  SIZE (the whole HMI but the view, 80-200 %, kept between sessions); no skybox at start; the centre notice shows
  WAITING FOR MISSION FILE then the loading's state and progress; axes marker in the bottom left corner; event marks
  as flat 2D points.
- **RADAR STATUS** as a schematic of the radar's flow per face in the commodity colours (`Schematic_colors.md`),
  SCHEM / TABLE toggle; its loads measured on the scheduler's executed tasks.
- **Columns**: dividing lines drawn by the columns so that every panel's top rule meets its line; the column widths
  held across a scenario load.
- **Message boxes**: no icon, no title bar, grey 1 px border, square corners; every window's title bar dark.
- **Narrow screens** (14 December 2026): the Player's columns fitted to the screen, the 3D view giving way first, the
  launch cells shrinking instead of being cut, no column collapsible; the 32:9 layout unchanged.

### Phase 6, 14 December 2026: live updates off the critical path, sky tolerance after turns (RT-6b)

Step approved by the user ("go", 14 December 2026); framing and measurements in `Realtime_pointing_model.md`
section 13. Every value below is a proposal [D] to validate (`tool.display.rt`, outside the values stamp).

- **An update is computed in a process of its own** (`update_worker` = process): the engine's kernels and the live
  allocator both hold the interpreter lock, a thread would only interleave them. The play keeps the adoption alone
  (0.02 s on one volume, 0.14 s on four, instead of 0.75 s and 4 s).
- **Adopted a fixed lag later**: lag = speed x 3 s, between 1 and 30 s of scenario; the play waits there when the
  result is not ready. Played = headless at the same speed.
- **Urgent updates** (own ship's command, or a turn of 0.2 deg/s or more) take the 1 s floor and cut a slower update
  short: without this rule a 90 deg turn lost 8252 looks on one face instead of 1000.
- **One update in flight**, later triggers coalesced; a failed or hung worker (300 s) is reported, the plan in play
  kept.
- **The "sky" trigger** is now "the update adopted used a stale sky": the former count of finished background results
  made the update's instant depend on the wall clock.
- **Sky tolerance** 0.5 deg of turn of a volume; and one sky slot per (volume, relieved or not): the relieved
  volume's request overwrote the full one's.
- Measured at x10: RV manoeuvre x2.0 -> x3.4, velocity frame (4 volumes) x1.8 -> x5.1 (x9.7 with a lag of 6 / 60 s,
  plans up to 60 s old: not proposed).


### 14 December 2026: VLS renamed cells

- **"VLS" dropped from the code and the documentation** (user, 14 December 2026): a vertical launching system means
  nothing in space, there is no vertical. Module `truth/cells.py` (was `truth/vls.py`), scenario key `ship.cells`
  (was `ship.vls`; the block keeps its own `packs` / `cells`, user: `ship.cells.cells` accepted), panel
  `ui/common/cells_panel.py` / `CellsPanel`, tokens `CELLS_FILL` / `CELLS_EDGE`, tests `tests/test_cells.py`, specs
  `game_ui/Cells_panel.md` and `Cells_panel_handoff.md`, progress items `CELLS` / `CELLS-MODEL`.
- **The shown texts kept for now**: the box title "VLS" and "NO VLS DATA" stay until the user decides their new
  wording.
- A scenario saved with a `vls` block no longer shows its inventory (the key is not read); only TEST_MOON_MASS_RAID
  had one, converted.

### 14 December 2026: RT-6b lag validated

- **Lag 3 s of wall time, capped at 30 s of scenario** (user, 14 December 2026): `tool.display.rt.update_lag_wall_s`
  and `update_lag_max_s` status V (#56, #58). The 6 / 60 s option (x9.7 instead of x5.1 on VELOCITY_FRAME at x10)
  is not taken: its plans could be adopted with inputs up to 60 s old. The other RT-6b values validated as proposed the
  same day (user): `update_worker` process (#55), `update_lag_min_s` 1 s (#57), `update_timeout_s` 300 s (#59),
  `sky_turn_reuse_deg` 0.5 deg (#60), `update_urgent_turn_dps` 0.2 deg/s (#61), all status V.

### 14 December 2026: documentation review, decisions

- **Full documentation review** (user, 14 December 2026: report the gaps and delays, correct everything): paths after
  the code reorganisation, scenario names, statuses lagging behind the work, the design text brought to V6.57.1.
- **Statuses set V** (user's go on the review's proposals): `tool.display.rt` `rerank_period_s` (#23),
  `library_positions_span` (#27), `split_res_deg` (#28), `sky_coarse_body_deg` and `sky_coarse_step_lam_d` (#31);
  every value of `[tool.display.hold]` (still provisional, to review after use).
- **Version targets dropped**: V6.58.0 at RT-4 and V6.60.0 at the end of rule-planner P4 were never applied; the RT
  keys sit outside the values stamp and no RF value changed, so MODEL_VERSION stays V6.57.1 until the RF model changes.
- **Closed**: SINC-d (every raw S2 variant within tolerance since V6.55.1); skeleton gaps C (live re-plan, followed on
  under RT-7 / RT-8) and D (live sky and surfaces; jammers followed under gap I).
- **Migration doc** marked superseded (history only); the render study points to `game_ui/Rationalised_UI_spec.md`.
- **Parameter trace**: the UI readers of `ownship.name` / `ownship.code` recorded by hand in `tools/gen_param_trace.py`
  (the N3 opens no window).
- Local leftovers of the old layout deleted (`app/gui`, `app/loop`, `app/suite`: bytecode only; `app/.exact_durations.json`).
- **Track cost grid out of the code** (user, 14 December 2026): the five constants of `radar/estimate/cost_estimate.py`
  (`TRACK_THETA_STEP_DEG`, `TRACK_RANGE_STEP`, `TRACK_STATE_RANGE_STEP`, `TRACK_TSYS_STEP_DB`, `TRACK_TSYS_DIR_DEG`)
  moved to `[tool.display.track_cost]` of `radar_system.toml`, values unchanged (0.5 deg, 1.01, 1.01, 0.1 dB, 1 deg),
  status D. Under tool.display like the RT keys: the values stamp is unchanged (checked, `d528d0e400635b66`), so the
  stored plans stay valid; no MODEL_VERSION change (same values). The code fingerprint changes (radar/ and the toml
  edited): the cached test cases are invalid until the next run.

### 14 December 2026: documentation in theme folders

- **Documentation reorganised by theme** (user, 14 December 2026: "reorganise the documents in folders by theme to avoid
  the mess"): `project/`, `reference/` (with `design/`), `radar/`, `tracking/`, `truth/`, `fidelity/`, `game_ui/`,
  `studies/`, `archive/`; `Working_notes/` kept where it is (the session-start rule names it). Index:
  `Documentation/README.md`. The superseded migration note moved to `archive/Migration_fast_architecture.md`.
- Every path `Documentation/<file>` of the repository rewritten (code comments, the toml's sources, the generators
  `tools/gen_progress.py`, `tools/gen_param_trace.py`, `tools/gen_reference_cases.py`); outputs of past runs
  (`tools/*/results`, `legacy/`) keep their old paths. Comments only in `radar/`, `infra/`, `cms/` and the toml: no
  value changed, no MODEL_VERSION change, but the code fingerprint changes (cached test cases recomputed at the next run).
- **Full documentation audit against the code** (user, same day) follows in the new layout, one sub-agent per theme.
- **Audit done** (same day) on every document but `tracking/`, `truth/`, `studies/` and `archive/` (that sub-agent was
  stopped before any edit; to redo). Text brought to the code; nothing changed in the code, the toml or a status.
  Code-side findings reported to the user, not acted on: `fastengine.py` `float(plan.get("t_s"))` raises on `t_s` None
  (likely cause of two test_rt failures); test_rt30 indexes the RT-6b sky slot without its 4th key; test_sim_view_offscreen
  stale since the skybox is off at start; `radar/rf/hold.py` ignores the RT-5 handover and judges the regime by the
  RULES LIGHT 2 deg rule; mission plans decision 4 (reuse of unchanged instants after an edit) not implemented as
  written; `PLOT_SIZE_PX` buried in `ui/common/sim_view.py`; `radar_status.py` writes its amber and red by hand; L10
  never tests the hostile identity its wording names; `tools/sinc/s1_engine.py` expects the plan rebuild the play no
  longer does; the test fingerprint does not hash `truth/`. `tools/sinc/report.py` pointed at the new folder.

### 14 December 2026: failures of the N3 of 14 December, revisit phase [D] #41 revised

- **Diagnosis** of the 8 failures of the N3 run on bbf2bc3, then fixes approved by the user and the named fast tests run
  one by one, all passing:
  - `radar/loop/fastengine.py` `hot_update` and `radar/loop/player.py` `RadarPlayer.hot_update`: `float(plan.get("t_s",
    t))` raised on a plan whose `"t_s"` is `None` (a plan of no instant); now the engine's present instant.
  - `test_rt30`: the RT-6b background sky has one slot per volume and relief, so its key has a 4th element; test brought
    to it.
  - `test_rt5_handover`: the handover was right (lost off = lost on + handed); the "same schedule" sum left out the
    looks still pending at the step's end, which differ when a look is handed over instead of lost; the pending looks
    now counted on both sides.
  - `test_rt6_a_scan_laid_again`: the test's box volume, turned 30 deg, was laid on a new lattice, so every pointing was
    appended (already laid at the present attitude) and `_relaid` had nothing to turn; the test now lays the same scans
    again (pointings reused, checked) and the expected difference shows.
  - `test_sim_view_offscreen`: stale since 13 December (skybox off at start in every view, no truth trail, array axes
    removed, 23f7516); expectations brought to the decisions.
  - `test_instant_profile_prices_the_tracks_by_the_step_3_3_model`: no code nor test change; the frozen exact value
    predates c99e242 (repointing acceleration 15 -> 7.9 deg/s2, lower Ku nav losses); the N3's exact case already gives
    the test's value bit for bit. Fixed by the pending refreeze, with `test_verdict_on_the_frozen_missions`.
- **[D] #41 revised** (user, 14 December 2026, option B against keeping the release): at a hot update, the wait to a
  matched source's next release is scaled to its new period, `next = t + (next - t) x P_new / P_old` (Poisson sources
  keep their own rescaling of the remaining draws). Reason: with the release kept, an operator speeding a search up
  waited up to one former period before any effect (seen in `test_rt5_reused_dwells`: after g = 2 then back, no look
  for 0.6 s). An update that changes no period is unchanged (`test_rt5_hot_update_with_the_plan_in_play_changes_nothing`
  passing). Engine scheduling only: no RF value, no MODEL_VERSION change (as RT-5 / RT-6); code fingerprint changed.

### 14 December 2026: pn guidance and target attitude toward a launched RV

- **User, 14 December 2026**: RVs must be able to be fired at other RVs. Launches already could (E1-4, 6 December); the
  gap was (a) the manual pn manoeuvre and the target attitude, which could not name a launched RV. Same-side targets
  and RVs that launch RVs: not wanted (normal as is). The Scenario Editor's interface for friendly RVs: to plan
  (task RV-FRIEND-UI).
- Decisions [D] approved by the user: the exclusions are those of the launches (the row itself and its own RVs);
  a target RV not launched yet or gone: guidance waits / stops as today; the target attitude follows the same rule,
  and a waypoint before the RV's appearance is refused.
- `truth/scenario.py` validation, `truth/attitude.py` message, `ui/common/scenario_tab.py`: the pn target becomes a
  choice list (it was free text); a new pn of the ship now defaults to the first valid target (it defaulted to the
  ship itself, which the validation refuses; user OK). Propagation unchanged (launched RVs are rows; guidance engages
  only while the target is active). Tests `test_pn_and_attitude_target_launched_rv` (new) and `test_action_list`
  passing.

### 14 December 2026: processing resized, face power derived, latency bound

- **User, 14 December 2026**: "the processing architecture is undersized", "range must be held", "the processing may
  consume far more than 50 kW if needed", "keep the feed by the faces". Seen on the scenario `new scenario.json`, volume
  S01 (full sphere, 15 000 km, revisit 30 s, 1000 m2): its t = 0 plan needs per face 1.45e19 op/s (the 50 kW ceiling
  gives 4e18), 860 TB/s of memory traffic, 747 S RX beams and 3.6 TB of buffers; the overloaded face gave a processing
  latency of 1.078e8 s, so no look's decision ever came (no looks nor beams in the Player).
- **Processing resized** (task PROC-SIZE, V6.58.0), values [D] approved by the user, design margin x2 over that need
  for the confirmations, the tracking and a second volume: `power.dbf_kw` 50 -> 400 kW (capacity 0.8 x 400 kW / 0.01 pJ
  = 3.2e19 op/s; the reference volume uses about 45 %), `compute.memory_bw_tbps` 200 -> 2000 TB/s, `compute.beams_max_S`
  512 -> 1536, `compute.memory_tb` 4 -> 8 TB. The old values and their reasons stay in the source texts.
- **Face power derived**: the processing stays fed by the faces. `power.face_elec_mw` (19.35, "= the face maximum draw")
  and `power.ship_elec_total_mw` (77.4, "= 4 x the face maximum draw") were entered copies of a derived value: removed
  from `radar_system.toml`; `radar_model.FACE_ELEC_POWER_MW` = `FACE_FEEDER_MAX_MW` (`face_max_draw_w`) and
  `radar_model.SHIP_ELEC_TOTAL_MW` = faces (`geometry.face_phi_deg`) x `FACE_FEEDER_MAX_MW`, read by every former reader
  (`infra/mission.py`, `radar/plan/allocation.py`, `radar/track/tracking.py`, `tools/gen_cost_table.py`,
  `ui/common/scene_view.py`, tests). With 400 kW they become about 19.72 MW and 78.9 MW (+350 kW / chain efficiency
  0.945 per face). The mission key `face_elec_mw` (an optional cap per face) is unchanged.
- **Latency bound (A)** in `radar/plan/compute.budget`: under the capacity, unchanged (dwell operations / capacity left);
  an overloaded face (load >= 1) processes at its full capacity, falling behind (dwell operations / capacity); in all
  cases the latency is capped at the volume's revisit period (`rr_target_s`, the period its looks are planned at). The
  overload stays flagged. Readers (`radar/loop/confirm.py`, `radar/loop/fastengine.py` p_rtt, scheduler, Monte Carlo)
  only read `processing_s`; no other copy of the formula (`radar/estimate`, `radar/rt`). The real-time play carries the
  compute section of t = 0 into its live updates (`radar/rt/play.py` CARRIED): the bound applies through it.
- **Open**: (1) PROC-B, the compute and memory limits in the waveform choice (RT library and LIGHT), to do; (2) the
  backend loop of a face (31 L/s, 1.24 MW) now carries 402 kW of beamforming / control at the ceiling: its heat at the
  face maximum draw is about 1.48 MW (load ~1.2), it saturates above about 15.3 MW of bus draw (was above the maximum
  draw): `thermal.backend_loop_flow_l_s` to review with the user; (3) `radar/estimate/cost_table.json` and
  `Documentation/reference/Parameter_traceability.md` must be generated again (`python tools/gen_cost_table.py`, the next
  N3). Values stamp and code fingerprint change: stored plans and cached test cases are invalid.
- **Backend loop** (user, 14 December 2026, same step): `thermal.backend_loop_flow_l_s` 31 -> 40 L/s [D] (capacity
  about 1.6 MW, load about 0.93 at the face maximum draw, 3.5 m/s in the 12 cm pipes); the cost table and the parameter
  traceability generated again.

### 14 December 2026: TAC DISP, the Player's tactical display

- **User, 14 December 2026**: a fourth view mode beside Truth / Radar / Both, TACTICAL DISPLAY: the radar's track
  positions dressed with the tactical symbology of Truth; the identity is the one the ship and the operator adopt, never
  the scenario's truth; pending by default.
- Decisions [D] approved by the user: key "TAC DISP"; shown: the tracks (TWS and Ku) with their symbols, the ownship,
  volumes, celestial bodies, track trails / velocity vectors / labels / beams per their own keys; hidden: the truth
  objects, the raw S and Ku plots, the false alarms; symbol frame and colour from the track's adopted identity, class
  glyph = the CMS's most probable class when its probability >= `tool.display.tactical_class_min_prob` (0.5), else the
  identity frame alone; overlapping tracks grouped as multitracks like the truth objects; size by TAC DISP SIZE; the
  symbols always drawn in this mode (the tactical symbology key ignored there); Both stays the default. Only the
  track's own fields feed its symbol (radar has no identity).
- `ui/common/view3d.py` (`track_class`, `tactical_symbol_path`, `track_symbol`), `ui/common/sim_view.py` (mode
  "tactical", `_radar_shows_tracks`, `_track_symbols`, `_track_clusters`), test `test_tactical_display_mode`;
  `Rationalised_UI_spec.md` 13.3, `RMPv2_specification.md` M16. Display only: no model value, no MODEL_VERSION change.

### 14 December 2026: manual classification, TAC DISP plots, common view options, view keys, plot frame, option pairs

- **MANUAL-ID (user, 14 December 2026)**, decisions [D] approved: in TAC DISP a right-click on a track opens a menu
  Friendly / Hostile / Suspect / Neutral / Unknown / "Remove manual classification" (TAC DISP only). The manual
  classification is applied where the CMS decides the identity (`cms/cms.py` `ProvisionalCMS.set_manual`, the map
  applied in `evaluate`; `Verdict.manual`, `Verdict.system_identity`; `Track.manual`) and feeds the threat scoring
  (levels and radar resources follow). Each action is applied at the engine's instant and recorded with it
  (`radar/loop/operator.py` OperatorLog, `RadarPlayer.classify`; the Player saves the play's actions in
  `<work file>.operator.json`); `sim/radar_run.run(operator=)` / `--operator` stops the engine exactly at each instant
  and applies it there (played = headless); the radar journal goes to version 7 (`op.*`: the actions applied; versions
  5 and 6 read with none). A seek keeps the actions of instants up to its own (the engine restarted empty, M8: the
  earlier classifications have no track left; a play with a seek back is not replayed exactly headless). Merge: the
  kept track keeps its manual identity, else takes the merged one's; a dropped track loses it. Display: " hostile M"
  after the class tag in the track label, "classification hostile M (operator)" in the track's Info. Not an RF model
  change: no MODEL_VERSION bump.
- **TACDISP-PLOTS (user, 14 December 2026)**: reverses the morning's "hidden in TAC DISP": the S and Ku plots, their
  datablocks and the false alarms follow their own keys in TAC DISP as in the radar mode (a datablock only with its
  band's plots). Start states out of the code, `tool.display.radar_beams / radar_s_plots / radar_ku_plots /
  radar_s_plot_data / radar_ku_plot_data / radar_false_alarms` = off / off / off / on / on / off.
- **VIEW-COMMON (user, 14 December 2026)**, replaces "each view its own settings" (30 October 2026): one set of display
  options common to the global, ship and orbital views (`[tool.display.view_common]`, the global view's former
  values); a change in a view holds in the others. Per view only its button colour and `ship_axes`
  (`[tool.display.view_<mode>]`, `sim_view.VIEW_OWN_KEYS`); the user's correction of the same day made the three
  durations (`duration_s`, `orbit_duration_s`, `track_vel_duration_s`) common too. The mission preparation's view reads
  its planned-trajectory start from `view_common`.
- **DUR 30 s (user, 14 December 2026)**: every DUR start value (trails, orbital vector, track velocity) 30 s
  (`view_common`; was 180 s global and ship, 600 s orbital).
- **VIEW-TOGGLES (user, 14 December 2026)**: BOTH removed; TRUTH, RADAR DATA (was RADAR) and TAC DISP are three
  independent keys, any combination, never none (the last key on stays on); RADAR DATA: plots, datablocks, false alarms,
  beams per their keys and the tracks as dots with labels; TAC DISP: the tracks as symbols and the manual
  classification; both on: the tracks once, as symbols; TRUTH with either: overlaid. `SimView.view_keys` replaces
  `radar_view`; `set_view_key`, `set_view_keys`. Player start: TAC DISP alone (`tool.display.view_truth_on` false,
  `view_radar_data_on` false, `view_tac_disp_on` true): nothing shown before the radar runs (user's correction), TRUTH
  never greyed. Choice made here: a view that never plays the radar (Scenario Editor, mission preparation) starts with
  TRUTH alone (else nothing could be seen or edited there; the mission preparation has no playback bar).
- **PLOT-FRAME (bug, user 14 December 2026)**: the plots' ship-frame positions were converted with the ship's attitude
  and position of the shown instant, so they turned with OWNSHIP during their persistence. Now each plot uses its own
  detection instant (`sim_view._ship_points_of`): global view, ICRF with the ship's state of that instant; ship and
  orbital views, turned from the ship's axes of that instant to the shown ones (as the track trails); the confirmed
  plots, the datablocks and the range projection copies use the same points.
- **OPT-PAIRS (user, 14 December 2026)**: RDR VLMS | VLM DATA, S PLTS | S DATA, KU PLTS | KU DATA on one line each, main
  key on the left; SHIP section SHIP AXES | ARR ZONES then RDR VLMS | VLM DATA. A main key off greys its second key (its
  state kept; the volume datablocks not drawn with RDR VLMS off), combined with the radar keys' greying while no radar
  runs (`SimView._sync_pairs`).
- Tests written, not run: `tests/test_track.py` (manual identity, merge rule, operator journal round trip),
  `tests/test_sim.py` (radar keys at start and TAC DISP plots, plot frame, option pairs, common view options; the TAC
  DISP and view-profile assertions brought to the new rules). `Documentation/reference/Parameter_traceability.md` to be
  generated again (`python tools/gen_param_trace.py`, or the next N3).

### 14 December 2026: RADAR STATUS V2, a plain table by face

- **User, 14 December 2026**: RADAR STATUS is hard to read: the abbreviations (TX S, PROC, MEM, DET, FA, ECL,
  LAT95/REQ, SKY dB, ATT SINCE T_NAV, /MIN OPEN LOST DROP ...) with implicit units, and a schematic (arrows, commodity
  colours) that does not help reading the state. Decisions: organised by face as today (F0-F3 and all faces) but
  readable; a V2 delivered beside V1 (third sub-key V2 after SCHEM / TABLE), V1 kept until the user validates V2 on
  screen, then removed; full words for every label with the unit next to the values and a tooltip (definition and
  source) per row; no schematic, a plain grid (sections Transmission, Processing, Heat, Detection, Confirmation,
  Tracking, Drift, Plan; columns F0 F1 F2 F3 All); colour only for the state of a value (normal / warning / alarm,
  no data grey) with V1's thresholds and a legend; every figure of V1 kept, each once; the same data and refresh path.
- Choices made here [D]: normal values in the text colour (V1: green), V1's green kept nowhere in V2; rates labelled
  "Looks", "Detections" ... with "/s" in the unit column rather than "Looks per second" (the width of the column);
  the column header "All" (tooltip: all faces, how each row is made); the ship's figures (tracks, lag, attitude) in
  the All column alone; shedding and overheat as two rows of words (none / P5 / P4, no / yes); the track lag always
  shown (V1: only above 0.5 s); the sky noise has no All value (V1 had none); the 60 s sparklines and the split bars
  of V1 not carried over (graphics, no figure); the schematic stays the view at start until V2 is validated.
- Code: `ui/common/radar_status_v2.py` (new; `QUANTITIES` holds every label, unit, definition and source, the
  documentation's table); `radar_schematic.digest` (the schematic's digest made a module function, shared, with the
  rejections and eclipsed confirmations summed and the heat / shedding worst added to its ALL figures);
  `radar_status.RadarStatusPanel` (third view and key, the digest computed once per refresh). V1's thresholds moved out
  of the code (rule 13): `tool.display.status_load_warn` 0.80, `status_load_alert` 0.95, `status_lag_warn_s` 0.5 s
  (values unchanged). `Rationalised_UI_spec.md` 13.4 (rules, thresholds, labels and definitions). Test written, not
  run: `tests/test_sim.py::test_radar_status_v2_table`. Display only: no model value, no MODEL_VERSION change.

### 14 December 2026: RADAR STATUS V2 removed

- **User, 14 December 2026**: RADAR STATUS V2 (the entry above) is not satisfying and is removed:
  `ui/common/radar_status_v2.py`, its wiring in `ui/common/radar_status.py`, its test and `Rationalised_UI_spec.md`
  13.4 (now a short "removed" note). Kept: the `status_*` thresholds of `[tool.display]` and
  `radar_schematic.digest`. Task STATUS-V2 dropped in `MVP_progress.toml`. Display only: no model value changed.

### 14 December 2026: the compute limits in the waveform choice (PROC-B, V6.59.0)

- **User, 14 December 2026, decisions 1-11 (all [D])**: until V6.58.0 the only compute filter of the waveform choice
  was the RX beams; the processing load, the memory traffic and the coherent buffers were only flagged after the plan.
  1. Processing per face <= `compute.load_max_frac` 0.9 of the capacity (as `compute.budget`: (ceiling - static -
     transport power) / e_op). 2. Memory traffic per face <= `compute.memory_bw_max_frac` 0.9 of the bandwidth.
     3. Coherent buffers per face <= `compute.memory_max_frac` 0.9 of `memory_tb`. The 10 % left are kept for the
     confirmations, the tracking and the in-flight reselection. 4. RX beams <= 100 % (unchanged).
  5. The same rule and the same helpers in the three planners: exact and RULES LIGHT (`radar/plan/optimizer.py`),
     real time (`radar/rt/allocate.py`, `radar/rt/mission.py`).
  6. The volumes of a face share its limits in proportion to their positions on it.
  7. A waveform is admissible for a volume only if its processing per second (cost per dwell x dwells per second at
     the volume's revisit), its memory traffic and its buffers stay within the volume's share of every face it covers.
  8. After the plan, per face: a face still above a limit gets ONE re-plan of its most compute-costly volume, its
     share reduced by the excess; flagged as today if still over.
  9. No waveform within the share: the range is held and the revisit stretched until the compute fits; the volume is
     DEGRADED, reason "compute", with the revisit obtained.
  10. Even at `compute.rr_stretch_max` (10) x the revisit: NOK "compute", the least costly waveform kept.
  11. The four values in `radar_system.toml` [compute] (D, 2026-12-14).
- Implementation and choices made here [D] (to confirm): the shares are counted before any plan at a common lattice
  (projected area cos(theta) dOmega of the volume on each face under the S scan limit at the core band's middle); a
  volume with no position on a face its plan spills onto gets 1 / (volumes on the face + 1) of it. A volume's share of
  the processing is checked in power (E_op ops + 0.9 E_bit bits <= 0.9 share (ceiling - static)), so that the
  volumes' transport powers add up to the face condition of decision 1. Buffers of a volume: max(1, rate x listening
  time) x one dwell's buffer (Little, at least the dwell processed); the face check uses the budget's figure (open
  windows x largest buffer, plus the flight tables). The waveforms a plan uses are checked; only when one is
  inadmissible are all the inadmissible ones left out (before the pruning of dominated candidates) and the plan
  solved once more. The stretch is triggered when no candidate is admissible OR when the plan within the limits has
  more positions short of range than the plan without (the range held); its factor is the one the plan without
  limits needs, then one correction; the NOK plan is made at rr_stretch_max x the revisit asked. The listening range
  of a volume relieving another (relief extension) is not counted in the admission (it is in the budget). Real time:
  the library's ranges stay those of the revisit asked when the revisit is stretched (loads re-planned, ranges not);
  no face-level re-plan (decision 8 in the exact / LIGHT runs only). The verdict's load ceiling (0.80 by default)
  stays below the planning limit 0.9: a face planned near 90 % shows its compute row in ALERT.
- Code: `radar/plan/compute.py` (`dwell_cost`, `dwell_compute_rate`, `face_compute_share`, `face_shares`, `share_of`,
  `nulled_from_sky`, `stretch_rule`; budget per face "limits" and per search volume "sectors", flag "above the
  planning limits"), `radar/plan/optimizer.py` (`compute_need`, `plan_all`, `plan_in_compute`, `compute_stretch`,
  `compute_shares`, `_best_plan_compute`, `_compute_replan`; result keys `compute_limit`, `compute_excluded`),
  `radar/rt/allocate.py` (`volume_plan` share / nulling, `rr_s`, `compute_limit`), `radar/rt/mission.py`,
  `radar/rt/library.py` (the share kept out of the library key), `radar/plan/validation.py` (row
  `<volume>.compute`). MODEL_VERSION 6.58.0 -> 6.59.0. Fast tests written, not run: `tests/test_physics.py::
  test_procb_*` (6).
- **User, 14 December 2026, after the report**: the agent's own choices accepted as coded: (A) a face where the volume
  has no counted position gets 1/(n+1) of it; (B) the processing checked in power, the transport included; (C) the
  revisit also stretched when the plan within limits holds its range on fewer positions; (D) real time: the ranges of
  the revisit asked kept when stretched, no face-level re-plan. (E) The verdict's compute rows (compute, processing
  power, memory bandwidth, memory) in ALERT above their planning limits (`compute.*_max_frac`, 0.9), not the mission's
  load ceiling 0.80, which stays for the other resources (`radar/plan/validation.py` `_COMPUTE_CEILING`). (F)
  `radar_design.tex`: the processing values brought to V6.58.0 (1536 S beams, 8 TB, 2000 TB/s, 400 kW, ~3e19 op/s,
  78.9 / 19.72 MW); the always-on consumption paragraph still of the 50 kW ceiling, marked to recompute.
  Fast tests run one by one and passing: the six `test_procb_*`, `test_compute_latency_bound`,
  `test_every_parameter_is_read_by_the_code`, `test_traceability_document_is_current`.

### 14 December 2026: manual characterisation of a track (MANUAL-CHAR)

- **MANUAL-CHAR (user, 14 December 2026)**, decisions 1-5 [D] approved: (1) in TAC DISP the right-click menu of a
  track holds a "Characterisation" submenu beside "Classification": the classes the CMS can propose, read from
  `radar_system.toml` through the CMS (`cms.manual_classes()`: the target library `[targets.*]` minus
  `cms.class_excluded`, today GENERIC, RV, SHIP, DEBRIS, DECOY, each checked to have a `threat.class_weight`), and
  "Remove manual characterisation". (2) The chosen class replaces the CMS's class probabilities (that class at 1.0):
  threat score (class weight), tactical symbol, label class tag `RV M`; Info line "characterisation RV M (operator)"
  or "RV 0.81 (CMS)". (3) The radar itself is unchanged (track revisit per class, allocation, tracker: the radar's
  own sizing class); CMS, display and threat only; no truth id reaches `radar/loop`. (4) Recorded and replayed as the
  identity: operator file and play journal at the engine's instant, headless replay (`--operator`); the radar journal
  goes to version 8; merge: the kept track's, else the merged one's; a seek drops the later actions. (5) Fast tests
  written, not run.
- Choices of the agent (to confirm): (A) the journal's op table holds a kind column: version 8 `op.t_s, op.track,
  op.kind ("identity" | "class"), op.value` in place of `op.identity`; a version 7 journal's `op.identity` is read as
  kind "identity"; versions 5 and 6 read with none. (B) The operator file goes to version 2, actions
  `{"t_s", "track", "kind", "value"}` (version 1, identities only, still read); `OperatorLog.state_at(t, kind)`,
  `record(t, track, value, kind)`, `apply(eng, track, value, kind)`. (C) The manual class also feeds the CMS's L10
  rule (its class test reads the same probabilities as the score). (D) The label shows `RV M` in place of `RV 1.00`
  (the probability of a class given by hand says nothing); the Info's class list reads "classes (operator)". (E) The
  MANUAL-ID menu items moved into a "Classification" submenu (two submenus side by side, section title the track's
  name). (F) A removal shows the CMS's own probabilities of its last evaluation (none before its first answer). (G)
  Identity and class are independent: removing one leaves the other. (H) The menu's entries come from a pure
  function (`sim_view.operator_menu_entries`) so that the menu is tested without a window.
- Code: `cms/cms.py` (`manual_classes`, `ProvisionalCMS.set_manual_class` / `system_probs`, `Verdict.class_manual` /
  `system_probs`), `radar/loop/track.py` (`Track.class_manual`, `TrackManager.set_manual_class`, the level answer and
  the merge, snapshot `class_manual`), `radar/loop/operator.py`, `radar/loop/player.py` (`RadarPlayer.characterise`),
  `radar/loop/journal.py`, `sim/radar_run.py`, `ui/common/radar_process.py` (command `("characterise", track,
  class)`), `ui/common/radar_layer.py`, `ui/common/sim_view.py`. No `radar_system.toml` value, no MODEL_VERSION
  change; code fingerprint changed. Tests written, not run: `tests/test_track.py::test_manual_class_*` (2),
  `test_operator_actions_both_kinds_round_trip`, `test_radar_journal_version_7_still_read`,
  `test_operator_actions_journal_round_trip` (adapted to kind / value), `tests/test_sim.py::
  test_track_menu_classification_and_characterisation`.

### 14 December 2026: real-time truth, study RTT-0

- **RTT-0 (user, 14 December 2026)**: the scenario loaded in the Player is to be propagated while it plays (no film
  computed beforehand), so that events decided during the play (KV launches, later the player steering the ship)
  change the world from the played instant on. Study written: `Documentation/truth/Realtime_truth_specification.md`
  (inventory of every reader of `Truth` by time class, file:line; the radar engine needs the present only; the
  blocking items are the whole-run journal, Geometry and surfaces table, the future reads of the Player's display,
  `BackgroundReplanner` and the precomputed plans; `LiveSim` is already a stream).
- Values V1-V12 accepted wholesale by the user (14 December 2026), all [D]: (V9) the engine process becomes the
  simulation process, owner of the truth, clock, radar and operator actions, started even radar off; the GUI only
  displays; (V9b) the record in shared memory (fallback: replicas); (V3) `sim.checkpoint_s` 10 s kept; (V1)
  `sim.stream.lead_s` 10 s; (V2) `sim.stream.lead_min_s` 2 s, below it the clock waits ("TRUTH LAG"); (V4) every
  checkpoint kept; (V7) an injected event takes effect at the first `sim.step_s` boundary at or after the engine's
  judged horizon, journalled; (V6) a forward seek beyond the computed truth computes up to it with a progress; (V5,
  V5b) look-ahead copy 600 s, refreshed every 10 s and after each event, for PLN TRAJ, closest approach, encounter;
  (V11) event marks: past and within the look-ahead; (V10) play duration `meta.duration_s`, ended by the ship's loss;
  (V8) the Player plays the real-time radar model only; (V12) the journal `.npz` of a play optional, saved on demand.
- Lots revised: RTT-1 TruthStream, RTT-2 compatibility, RTT-3 simulation process, RTT-4 GUI, RTT-5 injected events;
  then KVL-1..4. No code, no `radar_system.toml` value yet (the `[sim.stream]` keys come with RTT-1).
- Measured the same day (`tools/rtt_live_cost.py`, LiveSim in 1 s chunks): ships alone and a few RVs x300-x7800;
  MASS_RAID (156 rows) x15 and a 128-RV salvo x18 on average, about x1 at the worst chunk; a first-use numba
  compilation stalls 5.4 s. Lot RTT-1a added before RTT-1: the RV guidance compiled and the kernels warmed up at load.
- RTT-1a (user, 14 December 2026): the compiled RV guidance may differ from today's to rounding (not to the bit); the RV
  trajectories and the frozen test values may change slightly (refreeze on the user's call).

### 15 December 2026: RTT-1a task 2, the RV guidance compiled (V6.59.1)

- The launched RVs' control of a sub-step runs in one numba kernel over every RV (`truth/fast.py rv_control_all`);
  the per-RV numpy loop kept (`LiveSim.rv_compiled = False`, numba off). Same results to rounding (user's choice):
  1.4 cm at most on TEST_MOON_MASS_RAID, impact times unchanged. Fast test written, not run:
  `tests/test_sim.py::test_rv_control_compiled_matches_numpy`.
- Measured (`tools/rtt_live_cost.py`, now with the worst 10 s window = the stream's lead): MASS_RAID x15 -> x152 mean,
  worst 10 s window x58; 128-RV salvo x18 -> x186 mean, worst window x30; the 5.4 s first-use stall gone (numba
  cache). x100 not yet held while a salvo flies. Profile after: the kernel 2.6 s (small allocations, one core), the
  RK4 with burns running in numpy (`_accel`, `_rk4`) 2.0 s of 4.6 s on MASS_RAID.

- RTT-1a task 3 (15 December 2026): the RV kernel split per RV (`fast._rv_one`), run on all the cores
  (`fast.rv_control_par`, prange, under `PAR_LOCK`) from `sim.parallel_min_rows` (32) RVs: bit-identical to the serial
  kernel on MASS_RAID and the 128 salvo; MASS_RAID 4.08 -> 2.51 s, salvo 2.70 -> 1.56 s.
- RTT-1a task 4 (15 December 2026): a step with held thrusts (the launched RVs' motor and DACS, inertial burns) goes
  through the compiled RK4 (`fast.rk4_step` with `extra`, `LiveSim._held_accel`); burns in a turning frame (rtn, pnr)
  keep the numpy step. Same bits as the numpy step on the RV scenarios, MASS_RAID and the 128 salvo (only the RV's
  thrust added to the gravity: the same operations); no MODEL_VERSION change (results unchanged). Fast test
  `test_rk4_with_held_thrust_compiled_matches_numpy` written, not run.
- Measured after tasks 3 and 4 (`tools/rtt_live_cost.py`): MASS_RAID x489 mean, worst 10 s window x116; 128 salvo
  x641 mean, worst window x100 (at the limit); no first-use stall (numba cache). RTT-1a closed; the kernels' warm-up
  at load moves to RTT-1 (the stream's start).

### 15 December 2026: RTT-1, the truth stream (framing and task 1)

- RTT-1 framing accepted by the user (15 December 2026): seven tasks (1 TruthStream in-process, 2 kernels warmed up
  at load, 3 worker thread holding the lead, 4 incremental Geometry, 5 incremental surfaces table, 6 read guard past
  t_avail, 7 record in shared memory); values [D]: `sim.stream.lead_s` 10 s, `lead_min_s` 2 s, `chunk_s` 1 s (the
  worker's advance and the geometry / surfaces block; to measure in task 4), `idle_ms` 5 ms (the worker's wait at the
  lead). Not in RTT-1: radar engine and Player wiring (RTT-3/4), events (RTT-5), look-ahead copy (RTT-4).
- Task 1: `truth/stream.py` TruthStream over LiveSim: `t_avail` (last recorded instant), `epoch` (bumped by a seek
  back), `advance_to`, `ensure`, `seek` (restore of the last checkpoint at or before t), `truth()`. Fast tests
  written, not run: `tests/test_stream.py::test_stream_in_chunks_equals_propagate`,
  `::test_stream_seek_back_then_on_equals_propagate`.

- Task 2: `truth/stream.warm_up()` runs two 20 s warm-up scenarios (2 and parallel_min_rows RVs launched and
  standalone, turning-frame and inertial burns) once per process: every propagation kernel compiled or loaded (0.6 s
  from the numba cache). Test `test_warm_up_compiles_the_propagation_kernels` passed; the two task 1 tests passed.
- Task 3: `truth/stream.StreamWorker`: the stream advanced in a thread, chunk_s at a time up to played + lead_s,
  idle_ms wait at the lead, `lag` (TRUTH LAG under lead_min_s), pause / resume / stop, seek and ensure under its lock,
  errors kept for the owner. Keys `[sim.stream]` lead_s 10 s, lead_min_s 2 s, chunk_s 1 s, idle_ms 5 ms ([D]) in
  `radar_system.toml`. Test `test_worker_keeps_the_lead_and_stops` passed.
- Task 4 (part 1): `truth/stream.GeometryStream` (TruthStream(with_geometry=True)): the geometry of each new block of
  records, kept in arrays sized for the run, truncated by a seek back; same bits as the whole geometry (test
  `test_geometry_block_by_block_equals_whole` passed). An instant's geometry waits for the NEXT record (the ship's
  rotation in the array velocity and the attitudes interpolate up to it): it covers t_avail minus one record while
  the run goes on (`t_geo`); computed at t_avail it differed (range rate 0.5 m/s, a launched RV's aspect). Cost per
  call measured: RV_ATTACK 1.3 ms (1 record) / 2.5 ms (10), MASS_RAID 10.2 / 12.7 ms; whole run 0.36 ms per record:
  the per-object set-up of each call dominates (at x100 with 1 s blocks, MASS_RAID ~1 s of CPU per wall second).
- Task 4 (part 2): `rcs_truth.file_of(..., defaults)`: the class RCS files read once per geometry call, not per
  object (85 % of a block); same bits (test passed again). Per call now: RV_ATTACK 1.1 / 2.0 / 2.3 ms (blocks of 1 /
  5 / 10 records), MASS_RAID 3.7 / 5.6 / 7.7 ms. At x100, MASS_RAID with 1 s blocks: ~0.37 s of CPU per wall second
  for the geometry, on top of the truth (~0.86 s in its worst 10 s window): above one core; 5 s blocks: ~0.11 s.
- Task 4 (part 3, user 15 December 2026: keep chunk_s 1 s and prepare per stream): `geometry.geometry_prep(sc,
  truth)` (per object: targets, aspect tables, RCS offsets and files, nose rules, tumble axes, attitude columns) computed
  once by the stream and passed to `geometry(prep=)`; the appearance times (set at the spawn) read at each call. Same
  values as the committed geometry on RV_ATTACK, MASS_RAID, BASIC, INTERCEPTION (all fields, 600 instants); stream test
  passed. Per 1 s block: MASS_RAID 1.5 ms (10.2 at first), RV_ATTACK 0.9 ms; at x100 ~0.15 s of CPU per wall second.
  To revisit at RTT-5: an event that adds rows (a KV launched in play) needs the prep again.
- Task 5: `sim/radar_run.StreamSurfaces`: the surfaces table made from the stream's geometry as it grows (no geometry
  of its own: ground_sky_step_s = log_step_s, checked), rows dropped after a seek back (`GeometryStream.cuts`);
  `surface_row` split out of `_surfaces_at_fn` (unchanged otherwise). Test `test_stream_surfaces_equal_the_whole_table`
  passed (every sample equal, seek back included).
- Task 6: read guard. `Truth.complete` (default True; a stream's truth False until its end), `Truth.readable(t, step)` /
  `readable_many`: an incomplete truth reads states and attitudes up to its last record, a read over the step that
  starts at t (the ship's rate, the apertures' velocity) strictly before it; past that `TruthAhead`, or bounded just
  before the last record with one message (`propagate.AHEAD_MODE` "clamp", for the play). Called in `states_at`,
  `_ship_m`, `ship_rate_dps`, `ship_states_many`, `ship_m_many`, `_recorded_quats`, `_ShipAttitude.array_state`,
  `Truth.attitude`, `Oracle.candidates`; a body appearing at a stream's last record reads its recorded attitude there.
  Complete truths unchanged. `TruthStream.advance_to(t)` now runs until t_avail > t. All 7 tests of
  tests/test_stream.py passed.
- Task 7: `truth/shared.py`: `SharedRecord(stream)` moves the record (t_log, r_log, v_log, att_q, t_appear, t_impact,
  t_pn, miss) and the geometry arrays into shared memory once (full size from the start; LiveSim and GeometryStream
  write through their attributes, restore in place), a header (j_log, done, epoch, geometry count) published by the
  stream after each advance and seek; `SharedReader(spec)` maps them read-only in another process (truth(), complete
  once the run is over; geometry()). Test `test_shared_record_read_from_another_process` passed (a spawned process sees
  the same record, attitudes, geometry and header, then the whole run). RTT-1 closed: the 8 tests of
  tests/test_stream.py passed together. Attitude events and RV records are not shared (to send with the turns, RTT-3/4).

### 15 December 2026 -- RTT-2: compatibility of the batch path (user: RTT-2/3/4 autonomously, frequent c,p, N3 at the end)

- Nothing to change: the stream is built beside the batch path; `propagate()` = `LiveSim.run().truth()` gives a
  complete truth (`Truth.complete` True by default, the guard of RTT-1 task 6 a no-op on it), `load_journal` builds
  complete truths, every mission-preparation caller is unchanged. The refactored geometry (prep once per stream) was
  compared to HEAD before it on 4 TEST scenarios (identical, RTT-1 task 4).
- Check: 27 named fast tests over the truth, geometry, oracle, navigation, RV launch, journal and player clock passed
  (tests/test_sim.py and tests/test_loop.py, among them the two RTT-1a kernel tests run for the first time:
  `test_rv_control_compiled_matches_numpy`, `test_rk4_with_held_thrust_compiled_matches_numpy`). The full battery
  follows at the end of RTT-4 (N3, user).

### 15 December 2026 -- RTT-3: the radar engine fed by the truth stream (user: RTT-2/3/4 autonomously)

- `sim/radar_run.StreamWorld` [D]: the stream (`TruthStream(with_geometry=True)`) and its surfaces table; the readers
  (Oracle: truth and geometry; Navigation; DriftMeter) given views of the record, renewed when the engine needs more;
  `mission_at_fn` now reads the oracle's truth at each call. The engine may advance up to `readable_to` = the end of
  both the record and its geometry less `sim.stream.lead_min_s` (2 s: the look-ahead of the engine, the next record of
  the interpolation, the oracle's nearest geometry sample).
- `prepare(stream=True)`: no journal read or computed; the scenario read as the journal keeps it (JSON round trip);
  `model_version` / `params_hash` of the code. `run(stream=True)` / `--stream`: the stream advanced before each
  stretch of the engine (`world.ensure`), the run's end brought in when the ship is lost.
- Player: `PlayClock.limit` (target -> the instant the truth allows, never waits); `StreamWorld.allow` sets the
  worker's play instant and TRUTH LAG when it holds the play back; the engine process (`sim.stream.in_player`, new
  key [D] true) prepares with the stream, the real-time model only (V8; another model asked: said in the notice),
  seek through the stream, `truth_lag` and `t_end` in the turns; TRUTH LAG on the pace badge.
- Checks: `test_world_on_the_stream_answers_as_the_journal` passed (RV_ATTACK: navigation, surfaces, oracle answers
  to looks at every body every 13.7 s, mission at t, after a seek back, the worker and TRUTH LAG). Headless runs on
  the journal vs on the stream (scratch copies, light_online, no re-planning): TEST_MOON_BASIC 55 s identical to the
  bit (40 467 looks, 59 detections, scoring); TEST_MOON_MASS_RAID 400 s: 1 678 078 looks, 238 124 echoes, 6 485
  detections, every integer array and the scoring identical, floats within 2e-10 rad (directions) and 2e-6 dB (RCS):
  the journal keeps the geometry in float32 (`save_journal`), the stream's is not rounded -- the stream is the more
  exact of the two. Not a model change (MODEL_VERSION kept).


### 15 December 2026 -- RT-6 fix found in RTT-4: the real-time model spun above x10

- `radar/loop/replan.RealTimePlans._grid_next`: with a check step over 1 s (the rate cap: speed / rate_cap_per_s, so
  above x10 at 20 updates per second; x100 gives 5 s) the tolerance `ceil(lo / st - 1e-9)` rounded down to the
  instant just checked: `next_check` returned it again, `RadarPlayer.advance_to` checked it again forever (the frame
  budget is only tested after an engine step) and the Player's engine process froze at t = 0. Found by the RTT-4
  smoke run of the engine process at x100 (also on the journal: not an RTT change). Fix: the next grid instant is
  always after the last checked one. Steps of 1 s or less (headless speed 0: 0.5 s) gave that already: no result
  changes where the play advanced.

### 15 December 2026 -- RTT-4: the Player's display on the shared record (user: RTT-2/3/4 autonomously)

- [D] The display's record is a second stream of the same scenario in the engine process (`TruthStream` with its
  geometry and its own `StreamWorker`, `sim.stream.lookahead_s` = 600 s ahead of the play: V5 accepted), its record
  and geometry in shared memory (`truth/shared.SharedRecord`; spec and scenario in `ready`'s info), its attitude
  events and RV records in the turns when they change (`truth_lists`, at most every BOX_PERIOD_S). It replaces the
  look-ahead copy refreshed every `lookahead_refresh_s` of section 4 (run continuously: the same cost, no restore).
  Until an event is injected (RTT-5) it is the radar's truth to the bit; RTT-5 will read the present from the
  radar's record and keep this one for the predicted future.
- GUI: `RadarLayer` maps it (`SharedReader`, `truth_views()`; `AHEAD_MODE` clamp in the display's process; past
  readers kept mapped, `_OLD_READERS`); `PlayerWindow` in live mode reads no journal: the record shown at `ready`,
  its growth taken every `sim.stream.display_refresh_ms` (new key [D] 500 ms) through `SimView.grow_run` (scene and
  instant kept, the farthest range a running maximum). `SimView`: `_run_complete` / `duration` follow
  `Truth.complete` (the slider spans the scenario's duration while the record grows), `t_known()` bounds every read
  ahead of the instant shown (PLN TRAJ, attitudes, ORB VEL, closest approach, the shadow's exit, the encounter) to
  the record so far. TRUTH LAG on the pace badge.
- Checks: `test_view_follows_a_live_record` (global and ship views on a growing record with AHEAD_MODE raise: it
  found the PLN TRAJ read up to the scenario's end; fixed by `t_known`) and the 10 tests of tests/test_stream.py
  passed. Engine process smoke run (scratch copy of TEST_MOON_BASIC, x100, no GUI): ready in 34 s (the real-time
  model's start plan 25 s), display record 600 s ahead, play to t = 130 s in 40 s of wall time held by the real-time
  model's updates (not the truth: TRUTH LAG on 2 turns of 828), seek back with the epoch bumped. On screen: the
  user's check (RTT-4 owner both).
- Found on the way: the real-time model froze the Player above x10 (separate fix, entry above); the engine process
  does not end by itself when the display no longer reads its queue (`out_q.join_thread`): the Player terminates it
  after 2 s as before (unchanged).


### 15 December 2026 -- N3 after RTT-2/3/4 (killed twice for low memory) and the failures it showed
- Run: the N3 was stopped twice by the system for low memory (4 cases at once, then one case at a time with 4
  optimiser workers and one pytest worker: killed at 63 min, 564 of 573 suite tests done, snapshots not reached).
  Self-test and the 10 cases passed. 8 failures, all in tests/test_physics.py, rerun one by one (user: "relance les
  tests 1 par 1"):
  - stale since V6.58.0 (power.dbf_kw 50 -> 400 kW, 14 Dec): the model self-test's always-on check (106.9 -> 456.9 kW,
    1.784 -> 1.434 MW electrical for TX at 2 MW), test_model_selftest_passes, test_model_cli_selftest and
    test_always_on_consumption_and_bus_draw (52 -> 402 kW): expected values updated, the three pass;
  - from RTT: test_every_parameter_is_read_by_the_code did not see the [sim.stream] keys (read when a stream is built
    or played): truth/stream.py stream_settings() now holds the Player's side (in_player, lookahead_s,
    display_refresh_ms), used by ui/common/radar_process.py and ui/gui/player_window.py; the test builds a
    StreamWorker(None) and calls stream_settings(): passes; tests/test_stream.py (10) passes;
  - frozen snapshots older than V6.58.0 / V6.59.0 (memory_tb 4 -> 8 TB, processing capacity): test_compute_memory_counts,
    test_compute_budget_invariants, test_verdict_on_the_frozen_missions, test_instant_profile_prices_the_tracks_by_the_
    step_3_3_model (1.55836e-5 vs 1.55813e-5): refreeze on the user's call.
- radar/estimate/cost_table.json: regenerated by the N3, only its params_fingerprint changed (the [sim.stream] keys);
  the 3360 cells are identical.
- Not run: the last 9 suite tests and the snapshot tests (expected to differ until the refreeze).

### 15 December 2026 -- RTT-5a: the ownship's manoeuvres added during the play (user)

- RTT-5 split (user): RTT-5a the ownship's manoeuvres added live, propulsive or attitude ("une manoeuvre peut etre
  une manoeuvre propulsive ou d'attitude"); RTT-5b the RV launch injected (E1, E2: target an object of the scenario
  on a test path, cells consumed), before KVL.
- Decisions B1-B12 accepted [D] (B3 chosen over B3b; B5: thrust and attitude stay decoupled, the coupled thrust is a
  separate lot THRUST-COUPLED; B7 option c, user: no bound on a live burn's acceleration nor an impulse, as in the
  scenario editor, until the coupled-thrust lot gives the ship a maximum thrust -- the test scenario's own ship burn
  is 65 m/s2, above the class SHIP's 1 g):
  - B1 propulsive: impulse and burn (frames pnr default, rtn, inertial); B2 attitude: a waypoint, fixed (orbital or
    inertial) or a direction, roll, slew rate at most repointing.rate_max_dps; B4 no "target" attitude (a radar track
    needs KVL-1; a truth object would break radar-no-identity); no live pn / Singer; scenario items not edited;
  - B3 a live waypoint is inserted in the ship's list at its instant; the scenario's later waypoints stay in force;
  - B6 (= V7) effective instant: the first sim.step_s boundary at or after the instant asked and the engine's judged
    horizon (RadarPlayer.judged_horizon: k_c x q + lookahead_s); a later instant asked is kept (on its step);
  - B8 a burn may not overlap another burn of the ship; a waypoint not at the instant of another one; a waypoint during
    a slew is accepted (the slew goes to the new attitude);
  - B9 Tools > Add ownship manoeuvre... and the Add... button: kind, instant (now by default), the fields of the
    editor; B10 the 3D node later (RTT-5a2); B11 the list in the right column (OWNSHIP MANOEUVRES, above the cells),
    played ones greyed, Cancel on one still to come; B12 no pause: TRUTH LAG if the stream falls behind;
  - A9/A10: the display's look-ahead stream takes the event too and is recomputed by its worker from the event on;
    while it is short of lookahead_s ahead (by more than lead_s) the pace badge says PREDICTING... and PLN TRAJ stops
    where it is (t_known); A11 operator file version 3 (kinds manoeuvre / attitude with the event), A12 radar journal
    version 9 (op.* rows, value = the event in JSON).
- Code: truth/live_events.py (event form, check, apply, effective_t); truth/stream.TruthStream.inject / cancel /
  events (a rebuild: LiveSim of the scenario with the events, the record arrays kept -- they may be shared --,
  restored from the last checkpoint strictly before the event, as sim/live.resume; run back to the record's end so
  the readers lose nothing; epoch bumped, geometry truncated); a seek back drops the events after its instant (as the
  operator actions); LiveSim(sc, third=) takes over the other bodies' grid (no result change);
  radar/loop/operator.py (record_event, remove_event, events; apply_due / next_at pass over them),
  radar/loop/journal.py v9, sim/radar_run.run (events in the operator actions: stream forced, injected at the start:
  the same truth as played), ui/common/radar_process.py (commands live_event / cancel_event, turn keys live_events,
  sc, event_refused), ui/common/radar_layer.py, ui/common/live_events_panel.py, ui/gui/player_window.py,
  ui/common/sim_view.py (PREDICTING). No model value changed (MODEL_VERSION unchanged), no new parameter.
- Tests passed 15 December 2026: tests/test_stream.py test_live_events_keep_the_past_and_equal_the_scenario_holding_them,
  test_live_event_dropped_by_a_seek_back_or_cancelled, test_live_event_checks,
  test_world_with_live_events_answers_as_the_scenario_holding_them; version checks of tests/test_track.py updated
  (journal 9, operator file 3).

### 15 December 2026 -- RTT-5a2: the manoeuvre node in the Player (user)
- User: "Accepted wholesale" for N1-N8, then for the node's harmonisation with the rest of the UI U1-U9 (U1, neutral
  handles, over U1b).
- N1 "Place on path" in the propulsive page of the dialog, now not modal: a draft and its node on the ownship's
  planned path of the global view; the dialog and the node show the same values each way. N2 a draft "now" starts at
  the instant shown + 60 s (DRAFT_LEAD_S, [D]). N3 the play goes on; the node never goes before the engine's judged
  horizon (sent in each turn, RadarLayer.horizon); caught up, it is pushed along and the dialog says so. N4 a zero
  vector is refused at Apply (no empty manoeuvre in the journal). N5 "Edit..." on an event still to come: Apply
  cancels it and adds the new one (new id, both in the journal; no new engine command). N6 while the draft is edited
  the preview (prop.preview_path: the ship alone under the run's gravity, from the instant shown, with its manoeuvres
  still to come and the draft) is drawn beside the truth's planned path, which stays (no value of the Info panel
  taken from the preview); after Apply, PREDICTING as RTT-5a. N7 the editor's node settings, no new parameter. N8 one
  fast test.
- U1-U9 (the second commit of the lot): handles in TEXT at rest, FOCUS when hovered or pulled (no amber / red as
  decoration); ring in LINE_2, its colour giving the state (draft FOCUS, applied and still to come SELECT, refused or
  caught up CAUTION); the value as a data box (VIEW_TEXT_PX, values in DATA, capitals: DV, P N R, T, IN); the preview
  dashed thin in FOCUS; the Player's live manoeuvres still to come marked on PLN TRAJ (SELECT, a click selects it in
  the list) and the judged horizon marked LOCKED (TEXT_3); line widths as PLN TRAJ; the dialog and the editor's box
  with the same keys and vector boxes.
- Code (first commit): ui/common/maneuver_node.py (live mode: set_target(t_min=), live / replaces_path, the preview
  from the instant shown, the node pushed by the horizon, the ring clamped), ui/common/sim_view.py (a live draft keeps
  the truth's path and values; edit_manoeuvre(t_min=)), ui/common/radar_process.py (turn key horizon),
  ui/common/radar_layer.py (horizon), truth/live_events.py (draft, from_draft), ui/common/live_events_panel.py
  (ViewNodeHost, dialog not modal, Place on path, Apply / Discard, Edit...), ui/gui/player_window.py. No model value
  changed, no new parameter.
- Tests passed 15 December 2026: tests/test_stream.py test_live_manoeuvre_from_a_node_draft_edited (A1); the editor's
  node tests/test_sim.py test_manoeuvre_node (A2), test_pnr_frame_and_node_preview (A3); tests/test_loop.py
  test_player_export_to_display (A4). On-screen check of N1-N8 by the user: OK.
- U1-U9 coded (second commit, 15 December 2026): ui/common/maneuver_node.py (handles TEXT, hovered or pulled FOCUS;
  ring LINE_2 in the editor, live FOCUS for a draft and CAUTION when pushed by the horizon or refused at Apply,
  set_state; the data box beside the handles, in DATA, VIEW_TEXT_PX: DV or ACC, P N R in pnr, DUR, T, IN; the preview
  dashed in FOCUS, 1.5 px; glyph 3 px OWNSHIP, 2 px the others), ui/common/sim_view.py (live_marks: the lines still
  to come marked in SELECT on OWNSHIP's planned path, the scenario's own event marks of OWNSHIP's manoeuvres hidden
  then; a click on a mark selects its line, live_line_picked; the judged horizon a tick across the path, LOCKED, in
  TEXT_3), ui/common/live_events_panel.py (select_key, the node CAUTION on a refusal), ui/gui/player_window.py,
  ui/common/scenario_tab.py (the editor's vector boxes neutral, no more axis tint).
- Departures from the accepted text, said to the user: (1) a text actor has one colour, so the whole data box is in
  DATA (labels in capitals, not in another colour); (2) "applied and still to come SELECT" is carried by the marks of
  U6 (the node is gone after Apply); (3) U9: the editor's box edits the scenario in place and has no Apply / Discard,
  none added; only the vector boxes made alike (neutral); (4) U8: the other bodies' planned paths are drawn 1.5 px,
  not 2 px as written in U8; the node keeps 2 px for them as accepted.
- Test passed 15 December 2026: tests/test_sim.py test_manoeuvre_node (A2). On-screen check by the user.
- User, after a first look: the ship could not be selected in the global view at T0 (the U6 mark of the initial
  attitude, t = 0, lay on the ship and took the click): the marks now only for lines strictly to come, as the list,
  and a mark takes a click only when nearer than any body. The manoeuvre dialog as the pause menu (user): no title
  bar, square, 1 px LINE_2 frame on SURFACE, its title inside in TEXT_2 (ui/theme/chrome.plain_dialog, shared with
  the message boxes).

### 15 December 2026 -- RTT-5a3: the scenario's manoeuvres in OWNSHIP MANOEUVRES, the Player writes nothing (user)
- User, after the on-screen check of RTT-5a2 N1-N8 ("5a2 OK, one detail"): the manoeuvres prepared in the mission
  editor must be shown and editable in the Player's OWNSHIP MANOEUVRES too. Proposal M1-M9 "accepted wholesale, but":
  - M2 amended: no mention of a manoeuvre's origin (scenario or live);
  - M3 amended: the initial attitude (the waypoint at t = 0) not shown;
  - M4 amended: the past cannot be cancelled, but a burn under way can: removing its line stops it (cut short at the
    effective instant, the first sim.step_s boundary at or after the engine's judged horizon);
  - lines disappear from the list once the manoeuvre is executed (an impulse or a waypoint at its instant, a burn at
    its end);
  - M8 amended: the Player never writes the operator's actions next to the mission (no more <work file>.operator.json,
    for the manual identities / classes too); they go to the telemetry only, when there is one (a radar journal: none
    is written by the Player). The mission files are never changed by the Player.
- Accepted as proposed: M1 the propulsive manoeuvres (impulse, burn) and the attitude waypoints of the scenario in the
  same list, in time order; M5 Edit... on any line (with the node for a propulsive one): Apply takes it away, then adds
  the new live one (both events journalled); M6 a scenario item named by its index in the scenario's own list, its
  type and instant checked again (a replay on another scenario never removes another item); M7 the truth taken up
  from the checkpoint before the removal (a waypoint taken away: the one before stays in force); M8 operator action
  file version 4 (kind "remove"), radar journal version 10; M9 one fast test.
- Code: truth/live_events.py (REMOVE events, LINE, lines(), check_remove(), remove_event(); apply / apply_all rebuilt
  on one copy holding the items by their line key: the same scenarios as before for additions),
  truth/stream.TruthStream.inject (a REMOVE checked against the base scenario and the events), ui/common/radar_process.py
  (command remove_line in place of cancel_event: a live line still to come is cancelled as never taken, any other by a
  REMOVE; turn and ready keys "lines"; the save of the operator's actions removed), radar/loop/operator.py (v4, kind
  remove), radar/loop/journal.py (v10), ui/common/radar_layer.py (live_lines, cancel_live_event(key)),
  ui/common/live_events_panel.py (the lines still to come, no origin, Edit / Cancel on any line, a burn under way
  marked), ui/gui/player_window.py. No model value changed, no new parameter.
- Tests passed 15 December 2026: tests/test_stream.py test_scenario_manoeuvres_removed_cut_short_or_replaced_live;
  tests/test_track.py version checks (operator file 4, journal 10); with A1-A4 (RTT-5a2).

### 15 December 2026 -- test history (every test of every run) and N3_DESELECT
- User: "logger l'échec ou la réussite de tous les tests, pour tous les runs ... savoir quels tests réussissent tout le
  temps, pour les retirer et alléger la suite. On ne peut pas décemment faire 2h ou 3h de test par jour".
- tests/conftest.py: the controller appends one row per test to tests/test_history.csv as soon as it ends (time,
  run_id, kind, commit [+dirty], test, outcome passed / failed / error / skipped, duration_s, workers); a run killed
  half-way keeps its rows. tests/run_tests.py gives its passes one RADAR_RUN_ID / RADAR_RUN_KIND and logs its N3 items
  that are not pytest (self-test, cases, cost table, impact report) as N3::<item>. The file stays local (user:
  .git/info/exclude). Summary: tools/test_history.py (all; --always N: passed in every one of at least N runs, the
  costliest first, the candidates to take out; --failing; --since DATE).
- tests/run_tests.py N3_DESELECT="file::test,...": tests left out of the N3's suite (pytest --deselect); first use
  test_physics.py::test_saturation_table_only_when_asked (~94 min of the ~140 min suite, running at both N3 memory
  kills of 15 December). The refreeze does not need it (it reads the 10 cases only).

### 15 December 2026 -- N3 with 2 workers, without test_saturation_table_only_when_asked: 54.9 min
- Run: N3_DESELECT=tests/test_physics.py::test_saturation_table_only_when_asked, one case at a time with 2 optimiser
  workers, the suite on 2 workers (on 38bf584 + the test history, 476966e). Self-test and the 10 cases passed; suite
  574 passed, 1 failed, 3 skipped (23 min); snapshot and reference tests 23 passed: the refreeze of 0684720 holds,
  none needed. First pass in tests/test_history.csv (613 rows).
- The failure, test_progress.py::test_resume_after_an_interruption (reproduced alone): the simulated interruption
  (infra/checkpoint.Interrupted, raised when a part is written) was an Exception, and the relief's own
  `except Exception` in radar/plan/optimizer.py (a relief the model refuses: the run as it is) took it: the run went
  on without its relief, stopped one part later, and the resume read the relief back (hits 12 for 11). Hidden until
  the mission's parts became 22 and the middle interruption fell on relief#0. Interrupted is now a BaseException (it
  stands for the process being killed); tests/test_progress.py 7 passed. infra/ changed: the cached cases are computed
  again at the next N3 (outputs unchanged).
- tools/gen_reference_cases.py failed ("the reference cites tests that do not exist: ['tests']"): its pattern took
  \code{tests/test\_track.py} (a file, cited since 14 December) for a test named "tests"; the whole \code{...} must now
  be the name. Reference_cases.md regenerated: 310 tests cited (was 272).
- tests/slow_tests.json: the slow tier leaves out tests whose file no longer exists (a debug file's old duration);
  44 tests. Parameter_traceability.md regenerated by the N3 (readers recorded for the PROC-B keys; the deselected
  test reads no entry alone).

### 15 December 2026 -- RT-PERF: where the Player's computing power goes (user: "l'application est encore excessivement lente, même sur des scénarios vides")
- Measured with tools/rt_play_probe.py (new: a scenario played at xN without the GUI, the engine process sampled from
  inside; --timers, --thread, --capture module:function, --set key=value for the run only). TEST_MOON_BASIC at x10:
  x2.5 achieved, no TRUTH LAG; the truth costs about 1 ms per simulated second (both streams). The play holds at the
  adoption instant of each live update (every 30 s of scenario: period / load / sky triggers), the update taking
  10-14 s of wall time (start 21-30 s) for a lag of 3 s wall at x10 (update_lag_wall_s); at x1 too (lag 3 s).
- An update in series costs about 24 s: the volumes' sky (volume_sky, 11 calls of about 2 s: _environment_surfaces
  0.84 s, summarise 0.36 s, rises and refinement) and the clutter columns (27 calls of 0.2-0.5 s: relieved / full
  volume, spacings, jammer-free variant). The Moon (angular radius 44 deg) is adopted again at every update for its
  closing speed (about 12 m/s per 30 s, threshold 1 m/s) and the Sun for its move (about 1 deg per 30 s, threshold
  0.5 deg); every volume sky is then computed again, every column too. The threads of one process slow each other
  (GIL): a column call takes 0.09-0.22 s alone, 0.5-0.7 s in the engine.
- User: levers 1 + 5 ("1+5"), V1-V6 accepted wholesale (closing threshold 1 m/s and body reuse 0.5 deg unchanged,
  numba on one path shared by the exact planner and the live model, equality to rounding, target an update <= 3 s
  wall on TEST_MOON_BASIC); then, P1 alone being short (the Sun forces the recomputation anyway), the revised plan
  ("ok, continue"): P1' a surface layer per evaluation direction (the Moon's surface data kept while its geometry
  stays within the thresholds), P1'' the columns split (the part free of Doppler cached, the Doppler part redone),
  P5 numba on what stays hot, P6 the background sky in a process of its own.
- First levers coded (V6.59.2; the results equal to the bit on the captured calls: _environment_surfaces against
  surface_dirs + surface_info on 3000 directions around the Moon, a subset's per-direction values those of the whole,
  _surface_columns numba against numpy on 3 captured calls, the ADC margin over arrays in S and Ku): P1 (a body whose
  closing speed alone moved keeps its rise layer: LiveSky._geo), P1' (the S surface data per evaluation direction in
  a layer of LiveSky kept while the surfaces' geometry is adopted), the scan lattice's points kept apart from the
  classes, the clutter gain's bisection and the per-bin weighted quantile compiled, the main-lobe ADC margin over
  arrays (538 000 scalar calls per update before).
- Measured by replaying the captured update jobs (the worker process's path): 8.6 -> 7.7 s and 15.1 -> 12.5 s.
  The critical path is the clutter columns in the update thread (15-18 calls per update, the largest volume 365 000
  cells x 7 classes x 3 TX beams x 192 candidates): 0.28 s alone in a process, 0.85-1.07 s in the worker while the
  background sky thread computes (the GIL: 3-4x). P1'' (the columns' Doppler-free part cached) gains little: the
  clutter-blind cells, and so every quantile, follow the Doppler. Next: P6, the background sky in a process of its
  own.
- Then, still equal to the bit (captured calls against the committed version; the lattice on 30 random cases): the
  cells' order by their clutter ratio kept per process (_cells_by_y; the order does not depend on the Doppler nor
  the class) and every class's quantile in one compiled pass (_wq_sorted_by_class_nb); the scan lattice compiled
  (scanorder._lattice_nb); with one surface the clutter-blind score as (min_j a_j) y (a product by y >= 0 rounds
  monotonically). The largest column call 388 -> 144 ms. In the play (tools/rt_play_probe.py, TEST_MOON_BASIC, x10,
  updates in their process): updates 4.8-6.2 s (were 9-16 s), start 27 s (was 33 s), pace x3.67 (was x2.17). The
  target (3 s) is not reached: per update about 3.7 s of columns (0.2 s each, 18 calls) and 3.5-5.5 s of volume sky
  in the background thread, which slows the columns (GIL).
- Then: the live sky's sub-point tables (_Layer.sub, _Fixed.sub) grown by doubling: they were copied whole at every
  call (np.vstack on up to millions of rows x 16), which also loaded the memory for the other thread; the sky
  summary's main contributors by one bincount (the same sums in the same order, checked on 20 random cases). Replayed
  updates 6.4 -> 4.7 s and 8.0 -> 4.0 s; in the play (x10) still 4.7-6.1 s: the update process is 1.25-1.5x slower
  there than alone (to find).
- User, 15 December 2026, "Go avec ces valeurs" (V6.59.3, values [D]): update_lag_wall_s 3 -> 8 s, update_lag_max_s
  30 -> 80 s, update_min_spacing_s 10 s (new: the load and sky triggers wait that much scenario time after the last
  update asked, kept until then). Measured on TEST_MOON_BASIC: x1, after the 26 s start, every update adopted 8 s
  after its request with none waited for (x0.92 over 90 s with the start, was x0.54); x10, after the 28 s start, the
  speed held (x5.5 over 60 s with the start, was x3.7). Seen: one update of 20 s at x10 (turn trigger at t = 170 s,
  the volumes' frames having drifted over the 80 s lag). Open: the start, waited for (22-28 s).
  tests/test_rt.py::test_rt6_triggers_turn_body_period follows (the sky trigger waits the spacing).
- User, 15 December 2026: "Afficher une barre de progression pendant le calcul de la première mise à jour ... la
  barre existante, en bas à gauche"; A1-A5 accepted ("go", values [D], V6.59.4): the update the play waits for
  (start, seek) writes its stage in shared memory (radar/rt/play.UpdateProgress: the update process starting, each
  volume as it is planned, relief, engine plan, look tables), the engine process reads it every 0.25 s while it
  waits (HotPlans.update, on_progress) and sends ("progress", text, fraction) to the Player's bar. Shares
  0-75 % volumes, -85 % relief, -92 % engine plan, -100 % look tables (start_progress_split). Seen with the probe on
  TEST_MOON_BASIC: 0 % at 12 s, volume SP (1/4) 13-25 s (the first, cold), 75 % at 34 s, 100 % at 41 s.
- User, same day: "Supprimer tous les plans précalculés pour les scénarios existants, je veux tester le moteur real
  time": the mission plan sets (*.mission_plans), the cached start plans (*.plan_*.pkl and their tables) and the
  empty checkpoints folder deleted from scenarios/ (none tracked). The first load of a scenario computes its t = 0
  RULES LIGHT plan again (TEST_MOON_BASIC: about 6 min before the engine is ready, once).
- User, 15 December 2026: "L'application se lance toujours en plein écran sur seulement une partie de l'écran"
  (5120 x 1440 screen, scale 1). Measured: the Player maximized (isMaximized True) at 2458 x 1044, its content's
  size: showMaximized ran before the layout settled (the minimum height changing 1039 -> 1044 just after); a bare
  window and a second maximize gave 5120 x 1369. ui/theme/chrome.show_maximized: the screen's work area given first,
  then maximized; used by the Player, the Scenario Editor and Radar Mission Preparation (all three checked:
  5120 x 1369).
- User, 15 December 2026: a new tactical symbol set after AEGIS (A1-A9 accepted; then "styliser davantage ... encore
  trop flashy", the doubled frames equidistant): tools/gen_symbols_set2.py, NTDS open upper frames (friendly arc,
  hostile / suspect half diamond, unknown / pending half square, neutral wider and lower), 1.5 px frames, thin
  unfilled glyphs at 75 % opacity in the identity's colour (RV chevron, DECOY chevron over a bar, ST square with two
  arms, SHIP lozenge, DEBRIS cross, GENERIC dot), OWNSHIP circle with a cross; multitrack: a second frame 5 px inside
  the first, parallel to it (the same gap on the sides and under the top, the feet on one line). Then "Renommer le
  dossier AEGIS en Set2, toutes les autres icones dans Set1, dans le menu échap, tools, une option pour passer d'un
  set à l'autre": assets/symbols/Set1 (tools/gen_symbols.py) and Set2, tool.display.symbol_set = "Set2" at start,
  Tools > Symbol set switches every open 3D view (SimView.reload_symbols). A8 (corner brackets for the hooked track)
  not done yet.
- User, 15 December 2026: "sélectionner de multiples objets via un clic g + drag et création d'une box; le menu clic
  droit s'applique à toutes les pistes sélectionnées" (B1-B9 accepted): in every 3D view (SimView) a plain left drag
  longer than tool.display.box_select_drag_px (6 px) draws a box (dashed 1 px #E6E6E6 outline, 8 % fill) over the
  radar tracks; on release the tracks drawn inside are selected (a multitrack's symbol inside brings its members):
  one as a click, several under TRACKS_SEL + numbers, a square around each (one around a multitrack), Info "N
  TRACKS" with each track's classification and characterisation; an empty box or a click on nothing clears it. A
  right click on a selected track opens the track menu titled "N TRACKS" for all of them (an entry checked when every
  track has it, enabled when any can), each choice sent to each track; on a track outside the selection its own menu.
  Shift / Ctrl + left drag stay VTK's; a manoeuvre handle keeps its press. Tracks only (no truth objects, no target).
- User, 15 December 2026: "les trails sont irréguliers, il faut lisser davantage; leur impact en performance est
  massif" (T1-T4 accepted): a radar track's trail drawn through one point every tool.display.trail_step_s (0.5 s),
  each the centred mean of the track's estimates over trail_smooth_s (2 s), ended at the track's drawn place; each
  estimate placed once on arrival (its ICRF offset and place from the ship's state and attitude of its instant), a
  point whose window is complete kept, per frame one turn for the whole trail. Bench (20 tracks at 10 Hz, 30 s,
  a cheap stub attitude): ship view 39 -> 2.9 ms per frame, global view 28 -> 4.8 ms (the real attitude reads cost
  more: the old cost was higher in the play).
- User, 15 December 2026 (an error box in the Player: "'NoneType' object has no attribute 'T'", logged since 22:33):
  a seek back or a live event made the engine process restore a checkpoint and empty the shared record after it
  (LiveSim.restore) while the Player still held the former record's views: NaN rows, the ship's attitude None.
  restore no longer empties the record (every read stops at j_log) and _record writes each row whole at once; a
  reader on the former record sees whole former rows (tests/test_stream.py::test_reader_on_the_former_record_after_a_seek_back).
- User, 15 December 2026 (U1-U8 accepted, then "supprimer aussi le datablock de OWNSHIP"): the "3D view" column's
  keys (the views, Recenter view, the switches) tool.display.view_key_height_factor (2.0) times the standard key's
  height in the three tools (a key's "key_height_factor" property, kept by chrome._standard_size; TAC DISP SIZE /
  HMI SIZE / DURATION strips unchanged); the Player's ALARMS column removed (ui/common/alarms_panel.py kept, unused),
  in its place a column with Info (the rest of the height) and OWNSHIP MANOEUVRES, at Info's width (info_width),
  giving way as ALARMS did on a narrow screen; the right column keeps the launch cells and RADAR STATUS (the rest of
  the height), at the cells' width; the Scenario Editor's layout unchanged. OWNSHIP has no data box any more in the
  3D views (every tool).
- User, 15 December 2026 (RV launch in real time, then "à terme, le fichier mission ne décrira qu'un état initial ...
  on ne peut pas bloquer les actions du joueur arbitrairement avec des limites de type 32 lignes max"; "RV n'est
  qu'un exemple, le moteur doit aussi gérer l'apparition de débris, de STs, de ships": the dynamic world, G1-G10 and
  the lots DW-1..DW-5 accepted wholesale). G1 an open set of bodies (a body added keeps its id; a destroyed one stays,
  empty); G2 arrays grown by doubling (no game limit); G3 the record's time axis grown by chunks
  (sim.record_chunk_s = 60 s, doubled), the scenario's end a test end later (DW-5); G4 the shared record in
  generations (DW-2); G5 the propagation takes the new rows; G6 geometry and oracle refreshed (DW-3); G7 the Player's
  per-row caches (DW-4); G8 a "launch" live event (n, target among the truth's bodies, block), RVs numbered after the
  others; G9 the VLS cells a state of the ship (a launch refused only when no round is left); G10 the scenario's
  scripted launches and manoeuvres kept for the test scenarios.
  DW-1 done: truth/live_events.py SPAWN_KINDS "launch" (appended to ship.launches), "object" (an OBJECT appearing at
  the event's instant, relative state only: the only state given at its appearance) and "group" (around a body);
  TruthStream._rebuild: the same rows keep the record arrays (shared), other rows build the new run's own record and
  copy the past row by row (LiveSim.restore with source, as the editor's L3 resume); LiveSim: the record allocated
  for one chunk and doubled when full (_ensure_log; reserve_full for a shared record until DW-2); a row the
  checkpoint lacks takes its Singer state as in a run holding it from the start (first draw, one update per step up
  to the checkpoint). Check: TEST_MOON_RV_ATTACK with a launch of 2 RVs, a ship with a Singer manoeuvre and 4 debris
  around it injected at 120 / 130 / 150 s equals, to the bit, the scenario holding them
  (tests/test_stream.py::test_dynamic_world_bodies_added_equal_the_scenario_holding_them).
  Note: the rows keep the scenario's canonical order (ship, objects, group members, launched RVs), not an appended
  order (G1 as amended in the code): the readers re-derive their per-row data by id at each generation (DW-2..DW-4).
- DW-2 (dynamic world, G4, 15 December 2026): truth/shared.py by generations. The header is a block of its own for
  the whole play (j_log, done, epoch, geo_n, gen); each time the stream's arrays are replaced (the record grown by a
  chunk, a run with added rows, the geometry grown) publish() moves them into new blocks and writes the generation's
  spec (pickled) in the block <base>_g<gen>, then bumps gen; the owner keeps the last two generations, the reader
  maps the one the header names (tried again when already released) and closes its older ones once no view holds
  them. spec() is now {base, header}, the same for the whole play. GeometryStream grows with the record and, when
  rows are added, keeps its past by object id (a new object's columns those of a body that does not exist yet) and
  is prepared again. Check: tests/test_stream.py::test_dynamic_world_in_shared_generations (a reader process sees the
  new ids and the whole record; the geometry equals the scenario holding the bodies from the start). The Player's
  growth key takes the generation (its per-row caches for added rows: DW-4).
- User, 15 December 2026: "la sélection par box n'a pas l'air de marcher sur un seul objet. Elle doit le faire."
  The box took the radar tracks only (B-decisions: no truth objects): a box holding no track but a single body
  (OWNSHIP, an object of the truth shown, a multitrack) now selects it as a click (Info, the editor's tree);
  OWNSHIP inside with one object: the object; several bodies and no track: the selection cleared, as before.
  SimView._pick_points (shared by _pick), bodies_in_box; tests/test_sim.py::test_box_selection_of_tracks.
- DW-3 (dynamic world, 15 December 2026): the radar's world takes the bodies added during the play. Oracle.set_world
  (truth/oracle.py) takes the per-object data again when the rows change (classes, overrides from the scenario run,
  RCS files and offsets, attitude columns); StreamWorld._view gives it the stream's scenario (live events included)
  with the new views. The geometry was kept by object id in DW-2, the surfaces do not depend on the objects. The
  operator file goes to version 5: the spawn kinds ("launch", "object", "group") are truth actions, replayed by the
  headless run (sim/radar_run.run injects them as the Player did). Check: tests/test_stream.py::
  test_world_with_bodies_added_answers_as_the_scenario_holding_them (an RV launch and a debris group injected at 150 /
  170 s: navigation, surfaces and the oracle's answers equal those of the scenario holding them, their echoes given).
- User, 15 December 2026: "Ajouter un bouton dans la catégorie SHIP: INT DOM. Si ON, afficher le domaine d'intérêt à
  l'écran (sphère gris très légère, plus que les volumes radar). Défaut: OFF". SimView.cb_di ("Display domain of
  interest", legend INT DOM) in the Ship category, off at start in every view (tool.display.view_common.
  domain_of_interest = false); the sphere of cms.threat.di_radius_km (mission option, else 3000 km) on the ship's
  centre of gravity, unlit, tool.display.di_sphere_color "#b4b8c0" and di_sphere_opacity 0.06 [D] (volumes 0.2).
- User, 15 December 2026: "Les plots Ku d'une piste prennent la couleur de sa classification, mais pas les plots
  S. Corriger." A Ku plot carries its confirmation / update job (the display finds its track by job); an S plot
  that updated a track (tracker association, gap F) was marked job -2 and lost the track. Detection.track (radar side,
  -1: none) now holds the track an S detection updated (TrackManager.associate records it, confirm.py sets it); the
  3D views colour the plot by that track's classification. Check: tests/test_track.py::
  test_tws_then_ku_by_the_cms_level (the S plots holding a TWS track name it).

- User, 15 December 2026: "Le modèle NISO_LP a un souci de symétrie: certains éléments sont absents". assets/models/
  LP_NISO.obj completed by copies of existing parts only (96 faces, 128 vertices added, nothing moved): the beam at
  the main radiators' root (x -10..-8 m, z 7.4..56.2 m) mirrored to +X; the thin 45 deg plates (5 per group, radiator
  panel pitch) existed as one group of four: group 2 on the same beam on the other side of the radiators (mirror in
  y), and both groups on the +X half (mirror in x). Left as is: 24 hull facets near z 29 / 48 m whose mirror is
  offset by about 8 mm (tessellation), and the four 257-face parts at r ~9 m symmetric by 90 deg rotation only.
  The same file is copied to SER_CALCULATOR/models (not tracked); an RCS of LP_NISO computed before is to redo.
- User, 15 December 2026: "Nouveau terme: une piste poursuivie en Ku est dite en active tracking." Defined in
  Tracking_domain_specification.md (Terms); the track Info's mode reads ACTIVE TRACKING for a Ku track
  (sim_view.track_mode_name; the code keeps mode "ku"). The schematic's tracker line (TWS n KU n) to rename with the
  schematic rework under way.
- User, 15 December 2026 (proposal E1-E4, P1-P8, A1-A8 accepted, E3 not asked): the RADAR STATUS schematic shows the
  coolant at the inlet (thermal.coolant_inlet_c) and the outlet of each face loop (heat removed over flow x density x
  cp: the loop capacity while its buffer holds heat, else the heat in) and of the backend loop; a POWER bus (new token
  COMMODITY_COLORS electric #E6C84A [D]) above COOLING with the radar total against the pool; per face FEED (against
  the face maximum), AUX (ADC + receive chains, control, pumps), TRM DC and RF emitted per band (time on air x peak
  power, DC = RF / PAE sat: the per-volume PAE of the S search not known to the display), PROC 400 kW (the DBF
  ceiling, as the model counts it); the ALL FACES column the totals and the hottest outlet. Display only (digest of
  the figures received). The tracker line's KU counter reads AT (active tracking).
- User, 15 December 2026: "Ajouter deux fonctions au clic droit sur piste: Force Active Tracking (la piste passe en
  AT quelle que soit son identité et sa classe), et Prohibit Active Tracking (la piste restera en TWS quelle que soit
  son L, sa classe, et son identité). Quand une option est cochée, l'autre est grisée." Track.at_op ("force" /
  "prohibit" / ""), read first by TrackManager._mode_for; set_active_tracking(tid, value, t) applies it from the next
  manager cycle (a "mode" event, kept by adopt; a merge keeps the kept track's, else the merged one's). Operator
  action kind "at" (file version 6), recorded by RadarPlayer.active_tracking and replayed headless as the others;
  the track menu's top-level entries (one greyed while the other is checked; a checked one chosen again removes it;
  the box selection's menu the same for every selected track); Info mode "ACTIVE TRACKING (FORCED)" / "TWS (AT
  PROHIBITED)". A prohibited track out of its volume stays TWS (lost by misses if no search sees it: the operator's
  choice). Check: tests/test_track.py::test_force_and_prohibit_active_tracking.
- User, 16 December 2026: "Sur le schéma, ajouter une ligne cooling out avec la température." A dashed COOLING OUT
  return line under the inlet's, each loop's outlet rising into it from the right of its gauge (the face loops, and
  the backend loop's block when the ALL FACES column shows), broken where a feed crosses it; its legend "OUT xx °C"
  after "COOLING IN": the loops' mixed return (outlets weighted by their flows: the four face loops and the backend).
- User, 16 December 2026: DW-4 L1-L9 accepted wholesale ("travailler un L à la fois, avec màj doc et cp"). L1 a
  "Launch..." key in the VLS box and "Launch RV at <object>" on a truth object's right click; L2 the dialog (number,
  target among the truth's objects, default the selected, block auto / +Y / -Y, now or later); L3 the effective
  instant as the manoeuvres'; L4 each RV takes a round from the first loaded cell (A1, B1, ... P8), refused only when
  fewer rounds are left than asked; L5 no cells block: no limit; L6 the panel counts, the propagation keeps its
  physical cells (to unify later); L7 a launch a line of OWNSHIP MANOEUVRES, cancellable until fired; L8 a seek back
  gives the rounds back; L9 no Player key for the other bodies (engine only).
  L4 done: truth/cells.state_at / consume / rounds_left, the live check of a launch (truth/live_events.py);
  tests/test_cells.py::test_launches_consume_the_cells_in_order (L5 and L8 by the same function).
- DW-4 L5 / L8 (16 December 2026): no cells block, no inventory (state_at None, no limit, "NO VLS DATA"); the
  Player's VLS panel shows the cells at the instant played (CellsPanel.set_cells from PlayerWindow._cells_now on
  each refresh of the live record), so a seek back shows the rounds back. tests/test_cells.py::
  test_panel_follows_the_cells_at_the_instant.
- DW-4 L7 (16 December 2026): a launch of the ownship (scripted or live) is a LINE of OWNSHIP MANOEUVRES (kind
  "launch", "t = ... LAUNCH n RV -> target", not editable, its mark on the path as the manoeuvres'); "Cancel" before it
  fires takes it away with a REMOVE event that keeps it in the run marked cancelled (scenario key launches[].
  cancelled): its RVs never leave (LiveSim._spawn), it takes no round, and the RVs of later launches keep their
  numbers (a live launch is never dropped from the run, unlike a manoeuvre still to come: removing it would renumber
  RVs already flying). Once fired it can no longer be taken away. tests/test_stream.py::
  test_launch_lines_cancelled_before_they_fire.
- DW-4 L2 (user, 16 December 2026: "Implémenter uniquement la boite de dialogue, en autonome"): ui/common/launch_dialog.LaunchDialog,
  not modal as the manoeuvre dialog: number of RVs (at most the rounds left; no cells block: up to 128, no limit), the
  target among the scenario's bodies an ownship launch may aim at (launch_targets: objects, group members, the other
  ships' RVs; never the ship nor its own RVs), default the body passed (the selection, when it is one), the block
  auto / +Y / -Y, the instant now (read at Apply) or later; Apply refused in the dialog only for no target or more RVs
  than rounds left, the engine checking the rest. applied("launch", t_asked_s, item) has LiveEventsPanel.add_requested's
  signature (RadarLayer.add_live_event as it is). Not wired to any key yet (L1). tests/test_launch_dialog.py::
  test_launch_dialog_values_targets_and_rounds.
- DW-4 L1, the key (user, 16 December 2026: "Ajouter le bouton dans la colonne de gauche", in place of L1's VLS
  box key): "Launch..." in OWNSHIP MANOEUVRES' row (Add / Edit / Cancel / Launch), enabled as Add (live truth, radar
  ready); LiveEventsPanel.open_launch(target) opens the dialog (one at a time; called again it brings it forward,
  its target set) on the run's scenario (view.sc, its live events in) and the view's selection; its Apply sent as
  the panel's add_requested. The truth object's right-click entry ("Launch RV at <object>") still to do.
  tests/test_launch_dialog.py::test_launch_key_in_ownship_manoeuvres.
- DW-4 L1, the right click (user, 16 December 2026): a truth object's right click (SimView._on_right_click) offers
  "Launch RV at <object>" when the Player offers launches (SimView.launch_offered, set with the Launch... key: live
  truth, radar ready) and the object is a launch target (launch_dialog.launch_targets on the run's scenario: never
  the ownship nor its RVs); "Define as target" beside it only with another body selected, as before. The entry
  emits SimView.launch_requested(object), connected to LiveEventsPanel.open_launch (the dialog on that target; one
  at a time). The truth's objects are picked in the TRUTH view only (Radar view: tracks and OWNSHIP), so a track's
  launch is KVL-2's. L1 done. tests/test_launch_dialog.py::test_launch_entry_in_a_truth_objects_right_click.
- User, 16 December 2026: "le vaisseau a en fait 256 tubes, pas 128. Les colonnes ne changent pas, ce sont les lignes
  qui vont de 1 à 16 au lieu de 1 à 8." truth/cells.ROWS 8 -> 16: 256 cells A1-P16, 32 packs of 4 x 2 (A1-D2 to
  M15-P16), magazines A-H / I-P unchanged; the launch order runs on to P16; the panel draws 16 rows (its height
  doubles, its row labels as wide as "16"); the launch dialog's top without inventory follows the cell count (256).
  The physical deck blocks of the propagation (2 x 128 = 256 cells, truth/rv_launch) already held 256: unchanged
  (L6). TEST_MOON_MASS_RAID's loadout kept (rows 9-16 empty). tests/test_cells.py updated.
- User, 16 December 2026: "La nouvelle configuration par défaut est de deux K+ par silo, et quatre K par silo. Les
  lignes 1 à 8 sont chargées en K+, le reste en K. Mettre à jour les scénarios." Proposal C1-C6 / S1-S3 accepted as
  it stood. C1 a K+ cell 2 places (count 1-2), a K cell 4 (count 1-4), full by default (truth/cells.BOOSTED,
  STACK); C2 a K cell's four quadrants all places; C3 a K+ cell two halves side by side, an emptied half its K+
  greyed; C4 the launch order unchanged, a cell emptied whole before the next; C5 the summary 'K+ 256 / 256 (128
  cells x2)', 'K 512 / 512 (128 cells x4)'; C6 the launch dialog's top without inventory 1024. S1 the six
  scenarios/TEST_MOON_*.json carry cells.default_block() (rows 1-8 K+, 9-16 K; 32 packs), 'new scenario.json'
  (not tracked) left; S2 TEST_MOON_MASS_RAID's demo loadout replaced; S3 a new scenario of the editor starts with
  it, a scenario without a block keeps no inventory (L5). The block is in the scenario's fingerprint: the mission
  plans of MASS_RAID and RV_ATTACK are stale until recomputed (the Player plays RULES LIGHT online meanwhile). The
  physical cells of the propagation (one RV each) unchanged (L6).
- User, 16 December 2026: "Il faut que les KKV tirées par OWNSHIP soit basculées en ORT, own RV track. Une ORT est
  poursuivie en Ku avec les paramètres d'une piste de niveau L intermédiaire, jamais au max. Une ORT est
  impérativement classifiée AMI par le système, et son niveau L n'est pas calculé." Proposal (option A, the launch
  correlation; O1-O9) then "Implémenter ORT-1/4 en autonome". ORT-1 / ORT-2 (V6.60.0, INTERFACE_VERSION 6): [cms]
  ort_level 6, ort_window_s 30 s, ort_range_km 300 km, ort_block_side true, ort_class RV (all [D]); the CMS gives a
  new track to an ownship launch (RadarInputs.own_launches: the fire control's log, never Truth), its verdict fixed
  (L6, no score, friendly, RV, never dropped by the CMS); the track manager holds it in Ku, refuses the operator's
  classification, characterisation and AT choice, ends it on a merge with a track that is not an ORT. Detail:
  tracking/Tracking_domain_specification.md section 8. Fast tests: test_track.py::test_ort_* and the CMS / merge /
  operator tests (11 passed). The cached test cases are invalidated (radar/, cms/, radar_system.toml): N3 on the
  user's call.
  ORT-3 (display): "ORT" after the track's name in its label; Info: an "own RV track" line, classification
  "friendly (system: ORT)", characterisation "RV (system: ORT)"; the TAC DISP track menu all greyed on an ORT
  (ui/common/sim_view.operator_menu_entries). tests/test_sim.py::test_ort_track_menu_greyed_and_info.
  ORT-4: tracking specification section 8, tests/test_track.py::test_ort_own_launches_from_the_scenario_run,
  Reference_cases.md regenerated (tools/gen_reference_cases.py: it is generated, not edited by hand).
- User, 16 December 2026: "Retirer à la fenêtre de lancement le choix du bloc à utiliser." The launch dialog asks no
  block any more: its live event's item carries block "auto" (the system's: the target's side, the other block when
  full, truth/rv_launch.pick_block); scripted launches may still name +Y / -Y. ORT's block-side check therefore never
  applies to a launch from the dialog. tests/test_launch_dialog.py (3 passed).
- User, 16 December 2026: "Lorsqu'un départ de RV est autorisé, ajouter un délai de 1s avant le départ effectif.
  Pendant cette seconde, afficher le silo avec la couleur signifiant que le système est en préparation."
  Proposal P1-P8 accepted ("P1 à P8, ok"): P1 sim.rv_launch.prep_delay_s = 1.0 s [D]; P2 a live launch authorised at
  its effective instant leaves prep_delay_s later on a step boundary (live_events.launch_times; the launch keeps
  t_auth_s, the scenario accepts it), its line shows the departure; P3 a scripted launch's t_s stays its departure,
  prepared from t_s - 1 s; P4 cancellable until it leaves; P5 only the places it takes in preparation (Cell.preparing,
  the cell's last rounds); P6 amber (the in-use colours); P7 not counted as left; P8 a function of the instant
  played (a seek before the authorisation gives them back). The truth's departure is the launch's t_s as before.
- DW-4 L3 (user, 16 December 2026): a live launch is authorised at the effective instant a manoeuvre asked at the
  same time gets (live_events.effective_t: the first step boundary at or after the asked instant and the engine's
  horizon; ui/common/radar_process live_op) and leaves prep_delay_s later on a step (launch_times); its line shows
  the departure, its RV absent before it. tests/test_stream.py::test_launch_effective_instant_as_the_manoeuvres.
- DW-4 L6 (user, 16 December 2026): closed as accepted, nothing coded: the panel's cells (truth/cells, the inventory
  the launches consume) and the propagation's physical cells of the deck blocks +Y / -Y (truth/rv_launch, where
  each RV leaves from) stay two counts; to unify later (one cell id from the panel to the deck), noted in
  Cells_panel.md's open points.
- DW-4 L9 (user, 16 December 2026): no Player key for the other bodies' launches: a live launch is always the
  ownship's (ship.launches, RVs ship/RV#k); an enemy ship's launches are the scenario's, written in the Scenario
  Editor and flown by the engine, unchanged by a live launch and taking no round of the ownship's cells.
  tests/test_stream.py::test_other_bodies_launch_from_the_scenario_only. DW-4 done (L1-L9).
- User, 16 December 2026: "5a3, 5a2, 5a, sont testés et ok." RTT-5a (ownship manoeuvres added live), RTT-5a2
  (the 3D manoeuvre node in the Player, U1-U9 included) and RTT-5a3 (the scenario's manoeuvres edited or taken away
  live) checked on screen by the user: done. RTT-4 still waits for its on-screen check.
- User, 16 December 2026: "Les RV doivent pouvoir être lancés sur des objets issus de toutes les sources
  d'information: truth, radar, voire même piste manuelle quand ça sera implémenté." Steps listed (RV-0 framing,
  RV-1 target reference with its source, RV-2 guidance on a supplied state, RV-3 radar -> RV link, RV-4 the
  target track's life, RV-5 launch UI, RV-6 lines / journals / replay, RV-7 display, RV-8 manual tracks,
  RV-9 docs and tests; Realtime_truth_specification.md 6.1); KVL-1..4 folded into them (dropped). To recall at
  the resumption of work; nothing coded.
- DW-5 (user, 16 December 2026, "OK pour F1-F8 en bloc"): the play without an end date (G3, second half). F1
  meta.duration_s absent or null: no end date (a value keeps today's behaviour; the TEST_MOON scenarios keep
  theirs); F2 no new global parameter; F3 the other bodies' grid covers sim.record_chunk_s at first and doubles its
  points when a read goes past them (each point computed on its own: the bits of a grid sized for the span); F4 the
  run ends at the ship's loss only, the worker lead_s ahead with no cap (about 170 MB per hour for 1000 objects at
  log_step_s 1 s, per stream, an order of magnitude); F5 a live event at any instant past the judged horizon; F6
  the Player's slider over [0, t_known], growing; F7 the run-wide sizes refreshed on t_known; F8 the headless replay
  to the last instant played (operator file v6, radar journal v11). Lots DW-5a..d. (The F1-F8 text of the session
  before was not kept in a file: proposed again and accepted.)
  DW-5a done: truth/scenario.py duration(sc) (math.inf without an end date) and endless(sc); propagate.ThirdBodies
  grown by cover(t) (t_cover); LiveSim.endless, n_steps and n_log_full math.inf, run() refused on an endless
  scenario; live_events without an upper instant; truth/engine.py and sim/document.py read scn.duration. Check:
  tests/test_stream.py::test_endless_play_equals_a_bounded_run_cut_at_the_same_instant (a live launch, a seek back,
  bit-equal to the same scenario bounded at the instant reached; miss_km is a running minimum, so the reference is
  bounded at the states' instant). Open for DW-5c: the Scenario Editor's preview (sim/preview.py) would run without
  end on an endless scenario.
- DW-5b done (16 December 2026): sim/radar_run.prepare refuses a work file whose scenario has no end date without
  the truth stream (no whole run to journal); with it, Setup.duration_s math.inf and the run meta's duration_s None
  (plain JSON); run() needs t_end_s for such a scenario (DW-5d: the last instant played); the play process's clock
  without an end (PlayClock t_end_s None), ended only by the ship's loss (t_end brought in, as before); ready's
  duration_s None, RadarLayer.duration_s math.inf for it (the Player's slider and sizes in DW-5c). Check:
  tests/test_stream.py::test_endless_play_setup_and_headless_end (navigation equal to the bit to the bounded
  scenario's at 10 / 120 / 250 s).
- DW-5c (user, 16 December 2026, "OK pour C1 et C2"): C1 the Scenario Editor's properties carry a "No end date"
  box (the duration greyed, duration_s null; unticked, the duration again); C2 the approximate preview of a
  scenario without an end date covers its first tool.editor.endless_preview_s = 3600 s [D] (test scenarios last
  minutes to about 2 h). Coded: SimView.span() the live record's end without an end date (F6); extent() and
  horizon() (the run's length for the run-wide sizes, the end of a preview path: t_known without an end date, the
  former values otherwise) used by the paths' stride, the orbital vectors' grid, the lines' fading and the
  manoeuvre node (F7); the status line "no end date" / "first 3600 s (no end date)"; the live dialogs' instant
  fields bounded at 1e9 s without an end date (a widget range, as scenario_tab._duration). Check:
  tests/test_stream.py::test_endless_scenario_editor_preview_is_bounded (bit-equal to the preview bounded at
  3600 s); tests/test_sim.py::test_pnr_frame_and_node_preview. On-screen check by the user pending.
- DW-5d (user, 16 December 2026: "Finir en autonome tous les points liés à ce chantier. Exécuter les tests
  nécessaires automatiquement."): F8 as accepted named operator file version 6 and the last instant played written
  in it; the file was at version 6 already (kind "at", 15 December 2026) and the Player writes none (M8). Amended
  and done autonomously as proposed: F8a the operator log keeps t_played_s (a running maximum through
  RadarPlayer.advance_to, brought back by truncate on a seek), file version 7 (versions 1-6 read, t_played_s
  None); F8b sim/radar_run.run of a scenario without an end date stops at t_end_s, else at the operator file's
  t_played_s, else is refused; F8c radar journal version 11 (meta.duration_s None, meta.t_end_s the instant
  reached; no reader of meta.duration_s to adapt); F8d the Player still writes no operator file. MODEL_VERSION not
  raised (a bounded scenario's results unchanged to the bit). Checks: tests/test_stream.py::
  test_endless_headless_run_to_the_last_instant_played; tests/test_track.py::
  test_operator_actions_both_kinds_round_trip (its pinned versions raised to 7 / 11); the DW-5a/b/c tests and
  tests/test_loop.py::test_player_clock_to_engine_adapter passed again. Documentation: Realtime_truth_specification
  section 6.2. DW-5 left: the user's on-screen check of DW-5c.
- DL, the ship's data link (user, 16 December 2026, "OK pour le cadrage de la liaison en bloc"): a notional link,
  the ship sends every friendly object the state of every track its radar holds. D1 ideal link (no range, loss,
  rate limit or masking; every receiver the same picture); D2 a message per track at each publication by the
  tracker (opening, each S or Ku update, end) at the radar's decision instant, so played = headless; D3 received
  datalink.latency_s after it was sent, 0 s [D] (hard point left to RV-3: the truth's 10 s lead over the radar once
  an RV consumes the link); D4 "state" message (track, t_s, t_est_s, position and velocity in inertial axes from
  the central body when the navigation gives the ship's orbit, else from the ship; sigma_r_km, sigma_deg, CMS
  identity and most probable class; velocity added for PN guidance) and "drop" message (ended, or became an ORT);
  D5 every live track except the own RV tracks; D6 receivers: friendly objects and group members, the ownship's RVs
  (never another ship's RVs), on the world's side (sim/datalink.py, radar/loop/ sees no truth id); D7 module
  radar/loop/datalink.py (LinkPicture, proposed as DataLink: push, at, summary, reset at a seek), wired in the
  Player and the headless run; D8 radar journal version 12 (dl.* table); D9 the receiver's Info line "data link: n
  tracks, last message t s"; D10 documentation, no MODEL_VERSION (the radar model unchanged; cached test cases
  invalidated by the radar/ and radar_system.toml edits). Not in it: no consumer (RV-3), no uplink, no radio model.
  [datalink] left out of the computation stamps and the cost table fingerprint (infra/params.py). Checks:
  tests/test_track.py::test_datalink_messages_played_equal_headless, test_operator_actions_both_kinds_round_trip,
  test_target_tracked_within_its_sigmas_and_engines_equal, tests/test_stream.py::
  test_endless_headless_run_to_the_last_instant_played, tests/test_loop.py::test_player_clock_to_engine_adapter
  passed. Documentation: Realtime_truth_specification section 6.3. Left: the user's on-screen check of D9.
- DL amendment (user, 16 December 2026, "OK pour la fusion et l'extrapolation à l'envoi"): (1) a merge sends the
  kept track's state at the merge's instant (before it, the receivers kept the kept track's older state until its
  next update, up to 20 s at L0, and lost the object entirely when the kept track had been an ORT), and the merged
  track's "drop" names the kept one (merged_into, -1 otherwise: RV-4 follows the kept number); radar journal version
  13 (dl.merged_into, read as -1 in version 12). (2) Every "state" is extrapolated to its sent instant by the
  tracker's own model (its prediction, the manoeuvre noise M2 included; t_est_s = t_s, the predicted covariance's
  sigmas; the track unchanged); option B (periodic emission of the extrapolated track) not taken: event-driven
  sending kept, a fixed rate only if a receiver without its own extrapolation appears (RV-0). Found on the way: the
  tests' bare track manager (tests/test_track.py _bare_tm) had no link list, so every bare test ending a track
  failed on the drop; fixed in the helper. Checks: test_duplicate_tracks_merge_keep_older extended,
  test_datalink_messages_played_equal_headless amended (t_est_s = t_s, merged_into -1). Realtime_truth_specification
  6.3 D2, D4, D8.
- DL identity and class (user, 16 December 2026, "OK pour I1 à I5 en bloc"): a change of what a "state" carries
  besides the kinematics is sent at once instead of waiting for the track's next update (up to 20 s at L0). I1 a
  CMS verdict that changes the identity or the most probable class sends the state at the verdict's cycle (a change
  of the probabilities that keeps the first class sends nothing); I2 an operator's identity or class, set or
  removed, sends it at the engine's instant the action is applied (TrackManager.set_manual / set_manual_class take
  t, given by radar/loop/operator.apply; played = headless as the actions replay at their instants), nothing when
  the value sent is unchanged; I3 an ORT that becomes a track again is sent at once; I4 no hysteresis (at most one
  message per track per CMS period, D1); I5 the message is a full "state" (journal format unchanged, version 13),
  check tests/test_track.py::test_datalink_sends_identity_class_and_ort_end_changes. Not sent: a lost track kept for
  re-acquisition (D10), an ORT. Realtime_truth_specification 6.3 D2, I4.
- SAVE-AS (user, 16 December 2026, "OK pour E1 à E5 en bloc"; found: TEST_MOON_MASS_RAID_MOD, a copy of
  TEST_MOON_MASS_RAID saved from the Scenario Editor, had no watch volume, and the Player's radar start failed with
  "ValueError: the plan carries no rx_sll_db" from truth/radar_drift.plan_rx_sll_db): the Scenario Editor's save as
  wrote only the scenario section, and sim/document.save_sections gives a new file an empty mission. E1 a save as to
  another file takes the open file's mission (save_sections source=, ui/common/scenario_tab._write); E2 not its
  computed sections (results, profile, mission plans: the copied scenario is usually changed; the mission
  preparation's save as already took the scenario); E3 the Player's radar start refuses a mission without any
  watch volume before any computation, "the mission has no watch volume: define at least one in the Mission
  Preparation" (ui/common/radar_process.py; the headless prepare unchanged: a test prepares an empty mission on
  purpose); E4 TEST_MOON_MASS_RAID_MOD.json given back the mission of TEST_MOON_MASS_RAID.json (its scenario
  section unchanged; its mission plans to recompute from the GUI); E5 tests/test_sim.py::
  test_save_as_keeps_the_source_mission. Found on the way: tests/test_sim.py::test_load_save_roundtrip expected a
  missing duration_s to be an error, obsolete since DW-5a F1 (no duration_s = no end date): it now checks the
  epoch.
- DL Info line (user, 16 December 2026): "last message t s" (the sent instant) read as an age; now "last message
  x s ago" (the play's instant less the sent instant of the last message received).
- UL, the uplink (user, 16 December 2026, "go" on U1-U9): each friendly object sends the ship its own position through
  the link, logical flow only (no UI, no use by the tracker). U1 senders = friendly objects and group members; U2 a state
  every 1 s [D]; U3 latency 0 s [D]; U4 message t_s / sender / kind / frame / r_km / v_kms / sigma_r_km / sigma_v_kms /
  identity; U5 always inertial; U6 noise 0.01 km and 1e-4 km/s [D] seeded by (seed, instant, sender); U7 link numbers, no
  truth id; U8 "drop" when a sender no longer exists; U9 world-side UplinkSource, ship-side UplinkPicture, Player and
  headless wired, radar journal v14 (ul.*). RTT specification 6.3; test passed.
- UL-DISP (user, 16 December 2026, "go, V1-V9 en bloc"): TAC DISP draws the friendly objects received through the
  uplink. V1 TAC DISP alone; V2 the friendly frame, no class; V3 TAC DISP SIZE; V4 the received state advanced to the
  instant shown; V5 label `LNK nn`; V6 no multitrack; V7 shown even when the radar tracks the same body; V8 shown until
  a "drop"; V9 `data["uplink"]` sent when changed. Rationalised_UI_spec 13.3; tests/test_sim.py::
  test_tac_disp_shows_the_friendly_objects_received_through_the_link passed; on-screen check left.
- UL-INFO (user, 16 December 2026, "OK, go avec cette liste"): the `LNK nn` objects are selectable in TAC DISP (click:
  square + Info; double-click: centre) and their Info lists the last message's fields (link, instant and age, frame,
  identity sent, position / velocity with sigmas) plus range, azimuth / elevation, range rate and relative speed in the
  ship's axes. Display only: no model value, no MODEL_VERSION change. Rationalised_UI_spec 13.3; tests/test_sim.py::
  test_tac_disp_link_objects_are_selectable_and_show_their_message_in_info passed; on-screen check done (user).
- UL-CORR (user, 16 December 2026, "C1 a C6 en bloc, go"): the uplink objects are correlated with the radar tracks in
  the tracker, at each CMS cycle. C1 chi-square 6 dof, quantile 0.99 [D] (`tool.loop.link_corr_p`); C2 3 consecutive
  cycles to associate; C3 5 failed cycles to break; C4 one-to-one, best chi-square first; C5 the associated track's CMS own
  identity is the link's, the operator's overrides; C6 TAC DISP draws the track alone (`T0007 LNK 02`). The state kept
  of an associated track is the link's, not the radar's (user, 16 December 2026, the friend knows better where it is;
  `TrackManager._view`; the radar's filter goes on beside it for the test). MODEL_VERSION V6.61.0 (all cached cases invalidated). Realtime_truth_specification 6.3, Rationalised_UI_spec
  13.3; tests/test_track.py::test_uplink_objects_are_associated_with_their_radar_track and
  ::test_uplink_association_one_to_one_follows_drop_and_merge (written, not yet run).
- DATALINK UP / DWN (user, 16 December 2026): two keys in the Player's playback bar, both on at start (default [D]). UP off:
  OWNSHIP transmits nothing to the friendly objects (on again: every live track sent at once, the receivers restarting
  from nothing). DWN off: the ship receives none of the friendly objects' messages (the link objects vanish, the UL-CORR
  associations end). Commands `("datalink", up, down)` to the radar process; not in the headless run. Same MODEL_VERSION
  V6.61.0 as UL-CORR (not yet committed). Tests named in Realtime_truth_specification 6.3.
- UL-CORR fix (user's screenshot, 16 December 2026): no association on a settled track: chi-square 109 / 16.8, d pos 3.7 km: the
  radar's pointing bias (bias_mrad 0.5 per axis, ~1.2 km at 2350 km) is not in the filter's sigma. The test's covariance now holds it
  (across the line of sight, and bias x closing speed on the velocity); no new value. Track Info row `link test` (why / chi2 /
  streak) kept. test_link_association_allows_for_the_radar_pointing_bias passed.
- UL-CORR fix 2 (user's screenshot, 16 December 2026): after the bias, chi-square 38.5 / 16.8 with d pos 1.74 km (the bias) and d vel
  7 m/s: the track's velocity sigma ~1 m/s, the error the constant-velocity filter, the ship's rotation (it carries the bias) and
  the differential gravity leave. A velocity floor `tool.loop.link_corr_vel_floor_mps` 10 m/s [D] (accepted by the user, 16 December 2026) is added to the test's covariance
  (accepted). Info row `link test` splits the chi-square (p position, v velocity).
- UL-KEEP (user, 16 December 2026, K1-K9 accepted wholesale): a radar track associated with a link object keeps the identity
  the link gave once the link stops sending ("link gone": a drop, DWN off) (K1), for the track's life (K3), as the CMS's own
  identity (`TrackManager.link_ident` -> `cms.linked`); lost when the track no longer matches a link still sending (K2); a
  new link's identity replaces it (K4); the operator's still overrides (K5); a merge gives the kept track the absorbed
  one's when it has none (K6); an ORT never (K7); TAC DISP label without LNK nn, track Info row `link: identity from LNK nn
  (identity, last message x s ago)` (K8); no data link message for it (K9). The state goes back to the radar's at the
  break. MODEL_VERSION V6.62.0. test_link_identity_is_kept_after_the_link_stops_sending; DWN test aligned (identity kept).
- UL-LEVEL (user, 16 December 2026, N1-N10 accepted for a friendly track sent on the link; "do not hard-code what only holds
  because the ship receives friendly Ship / RV self-reports today: friends may later send their radar tracks, as the ship
  does"): a link message carries a threat level (field `level`, as `identity`), read as sent whatever the sender or the
  message kind; no level sent: none imposed. A friend's own-state message: `datalink.uplink_level` 2 [D] (N1), built in one
  place (`sim/datalink.own_report`). A track associated with a link object takes its live link's level (`link_level` ->
  `cms.link_level`): no hysteresis (N3), no low-threat cut (N4), bounded at n_levels - 2 (never the top level nor L10, N5),
  with that level's track parameters (L2: TWS); computed again when the association ends ("link gone" N7, "no longer
  matches" N8). `Verdict.link_level`. Radar journal v15 (`ul.level`, -1: none) (N2). Info: track `level: L2 (from LNK nn)`
  (N10), LNK object `level: L2 (sent)`. MODEL_VERSION V6.63.0 (all cached cases invalidated).
  test_link_level_is_imposed_while_the_association_lives; test_uplink_friendly_positions_reach_the_ship checks the level.
- Data link content (user, 16 December 2026): the track's level, its tracking mode, its RCS and its link association
  are NOT sent to the friendly objects (useless for the game); the velocity's sigma is. Receivers of the ship's tracks
  stay the friendly objects and the ownship's RVs (friendly ships' RVs do not receive; network membership from the
  identity: "useless for a video game").
- DL-SIGV (user, 16 December 2026, V1-V5 accepted): a "state" message carries `sigma_v_kms`, the velocity's 1-sigma per
  axis, sqrt(trace(P_vv) / 3) of the state sent (km/s, frame-free, the uplink's convention); radar journal v16
  (`dl.sigma_v_kms`, NaN before); no display. MODEL_VERSION V6.63.1. test_datalink_state_carries_the_velocity_sigma passed.
- F1 + F2a (user, 16 December 2026, from the TEST_MOON_MASS_RAID diagnostics, V6.64.0): F1 the tracks are estimated from
  the apertures (the measures' origin: pointing and range gates unchanged) and given from the centre of gravity at the
  tracker's boundary (state sent, uplink test, CMS reports, snapshot; + the lever arm env.ARRAY_FROM_CG_M by the radar's
  attitude, rate term left out): every FRIEND-1 range was 59.3 m short (sigma 0.1 m), now within its sigma. F2a the
  residual pointing bias (confirmation.bias_mrad) is counted in each measure's angular sigma (update, opening, gate),
  S and Ku (both carry it; the user's validation named Ku, the code shows S too). F2a did NOT fix the birth velocity
  (300-900 m/s off at 30 s, 24 m/s true; correlation chi-square 50-114): the bias cancels in the velocity; the cause
  is the filter's consistency (velocity sigma 86 m/s for a 680 m/s error at 5 s, after a manoeuvre inflation and a
  4-beam cluster update); a consistency diagnostic is next. The bias term of the UL-CORR test is kept (a constant bias
  does not average). 9 named fast tests passed.
- F3 (user, 16 December 2026, V6.65.0): the filter consistency diagnostic (FRIEND-1, TEST_MOON_MASS_RAID) showed four S
  plots at one instant collapsing the transverse sigma from 5.8 km to 50 m (error 3.7 km): the 0.1 m range, taken along
  the predicted direction and re-linearised about a turned direction, constrained the transverse through a -0.99
  range / transverse correlation (the range sphere's curvature, e^2 / 2r = 3.4 m for 2.6 km at 1000 km). The range
  variance now holds the curvature term (s2 / r)^2, s2 the predicted transverse variance per axis; no new value. A full
  covariance was already there (6 x 6, Joseph): the user asked whether one would help; answered no (the "banana" is
  not an ellipse; joint covariance of simultaneous plots and IEKF / UKF kept for after the MVP if needed). Result:
  error / sigma 0.1-1.3 over 30 s (was x50), velocity error 1.4 km/s at birth -> ~25 m/s at 20 s, no manoeuvre
  cascade; LNK 01 associated with FRIEND-1's track at 5.0 s and held to 40 s (chi-square 0.5-4.6 / 16.8). 9 named fast
  tests passed. Frozen track values to refreeze at the next N3.
- ORT-H (user, 16 December 2026, V6.66.0): the ORT diagnostic (TEST_MOON_MASS_RAID, 5 live salvos of 12 RVs: 52 of
  110 own RV tracks never ORT; overlapping windows, quota eaten by duplicates, first-sight-only decision) led to the
  hybrid ORT, proposed (options A uplink / B minimal fix / C hybrid, C recommended) and accepted wholesale (E1-E4,
  P1-P5, A1-A4, D1-D4): own RVs send their state on the uplink (`own: True`), the launch window gives a provisional
  ORT (most recent launch first, places given back), the association with an own RV's link object confirms it or
  makes one at any time, withdrawal when associated with another link or never associated. The first run (10-cycle
  delay) showed 11-15 s association delays = the RVs' 12.2 s motor burn (the track lags the 25 g boost): 46
  provisional ORTs withdrawn then confirmed 1-2 s later. The user chose option b: delay = an own RV's motor burn
  (derived from sim.rv_launch) + cms.ort_confirm_cycles 10 [D] CMS cycles (22.2 s). With the 10-cycle delay: 85 %
  confirmed, 11 % provisional, 5 % not ORT among the samples near an own RV; not re-run with option b. 12 named fast
  tests passed (2 re-run after option b). Also answered: the class / type study's conclusion recalled (11 questions
  still open).
- Link chain validated on screen by the user (16 December 2026): DL, DL-SW, UL, UL-DISP, UL-CORR, UL-KEEP, UL-LEVEL,
  TRK-LEVER (F1-F3) and ORT-H marked done. radar_design.tex / .pdf brought to V6.66.0 (78 pages: measure model of the
  tracker, ORT / ORT-H, data link, real-time truth, electrical budget derived); three stale spec sentences fixed (DWN off
  keeps the link identity; own RVs send on the uplink; ORT option B done by ORT-H); open point: the thermal budget's
  backend figure dates from the 50 kW processing ceiling. UI bug (user screenshot): in a window the Player ran past the
  screen (top cut, playback bar under the task bar): the right column (VLS over RADAR STATUS) was taller than the work
  area, the VLS panel's height fixed by its width; the panel's height now between its least-side and width-allowed
  heights, the cells shrinking to a short column (ui/common/cells_panel.py, test_cells_panel_shrinks_to_a_short_column);
  on-screen check by the user pending.
- User, 16 December 2026: the windowed Player fix (VLS panel following a short column) validated on screen ("C'est
  bon"); NARROW (narrow screens, 16:10, display scaling) closed for now, to revisit in V7.
- RT-PERF, 16 December 2026 (user: "Lancer la mesure", then "avancer sur 2 en autonome si pertinent", then "cp, et
  continue sur les pertes de faisceau"). Measured with tools/rt_play_probe.py, x10, 60 s of play: TEST_MOON_BASIC
  updates 3.9-5.3 s (were 4.7-6.2 s), pace x8.2 after the start (x8-9.5 per 5 s), start 24 s, no 20 s update; the
  first load 197 s (the RULES LIGHT start plan, the plans deleted 15 December). TEST_MOON_MASS_RAID: updates 0.35-0.44
  s, start 7.6 s, but the engine's main thread saturated, x2.9 (t = 172 s in 60 s): half of it in the Ku
  confirmation's looks (66 000 in 30 s), each recomputing the ship's attitude, every body's state and the apertures'.
  P6 (the background sky in a process) therefore not relevant and not done. Done instead (truth/oracle.py): Oracle.look
  computes the ship's attitude, the bodies' states, the apertures' state, the lines of sight and the occultations once
  per instant of the views read (forgotten by set_world); Oracle.candidates keeps only the bodies existing at one of
  the looks' instants. Look 0.23 -> 0.07 ms; MASS_RAID x2.9 -> x3.7 (t = 223 s in 60 s; x4.5-5.9 before the 150 RVs fly,
  x2.3-2.6 after). Equality to rounding (accepted for RT-PERF): a headless run to 200 s with the old and the new oracle
  gives the same looks (596 663), detections (2 402), ranges and RCS; some angles differ in the last bits (1e-12: the
  matrix products round with the arrays' memory alignment); two runs of the new code are equal to the bit. The three
  named oracle tests passed. Next (user): the beam losses in the echoes' judgement (_beam_loss_db, ~11 %).
- RT-PERF, 16 December 2026 (user "continue sur les pertes de faisceau", then "oui"): radar_model._beam_loss_db built
  the beam's azimuthal-mean array from its tuple at every echo's judgement (11 % of the engine on TEST_MOON_MASS_RAID);
  the arrays are now built once per beam (_beam_near, bounded cache), the same values to the bit. MASS_RAID x10: x3.7
  -> x3.9 (t = 235 s in 60 s; x4.3-6.3 before the RVs fly, x2.6-2.8 with 150 RVs). What remains is spread: the S
  looks' body states (~10 %, one instant each), the truth RCS tables (~5 %), the pre-filter and the revisits (~3 %
  each), the tracks' characterisation in the snapshot (~3 %). No test run for this step (a cached array, the same
  operations).
- User, 16 December 2026: the pending on-screen checks validated ("elles sont OK"): RTT-4 (look-ahead record, seek),
  DW-5 / DW-5c (endless play), SK-G4 (probable class on the track label), SK-view (free-fall velocity curve) marked
  done.
- User, 16 December 2026: "Supprimer de la doc les phases RV-0 à RV-9": the lots RV-0..RV-9 (RVs launched on targets
  of every information source) removed from MVP_progress, the roadmap, the RTT specification (section 6.1) and the
  design reference; the RVs keep guiding on their target's true state; KVL-1..4 stay dropped. The earlier entries of
  this journal that name them are kept as history.
- User, 16 December 2026 ("Go pour 5b", then "passe RTT-5b à fait"): RTT-5b (the ownship's RV launch injected during
  the play, cells consumed) found already realised by the dynamic world (DW-4 launch dialog / key / right click /
  cells, DW-5), its radar-track target dropped with KVL-1 and the RV lots; live salvos checked on screen with ORT-H;
  marked done, no code.
- RT-PERF V1 / V3, 17 December 2026 (user: review of an outside agent's uncommitted work, "Go pour tout"): V1, the
  oracle's per-instant values (ship attitude, bodies' and apertures' states, lines of sight, occultations) prepared in
  one batch for the candidate looks of a fast-engine round (Oracle.prepare_many, RadarInputs.oracle_prepare); the
  draft's hand-written copy of the Hermite / edge / attitude-rate / aperture formulas replaced by one batched
  implementation in truth/geometry.py (states_at_many, ship_rate_many, array_state_many; states_at, ship_rate_dps and
  array_state are their single instant, the same operations: bit-equal), used by look() and prepare_many alike; only
  TruthAhead caught (any other error propagates). V3, characterisation()'s RCS and manoeuvre statistics computed again
  only when a measures' window changed (memo kept by the TrackManager, forgotten with the track, not on the Track).
  Five named tests passed (oracle echoes, RCS draws, look_many = one at a time, characterisation x2). Measured
  (tools/rt_play_probe.py, x10, 60 s): TEST_MOON_MASS_RAID x3.9 -> x4.12 (t = 247 s in 60 s, was 235 s; x3.7-6.2
  before the RVs fly, x2.9-3.3 with 150 RVs, was x2.6-2.8).
- User, 17 December 2026 ("Récupérer RV-0 à RV-9, les remettre dans la documentation pour qu'un agent compétent
  travaille dessus"): the lots RV-0..RV-9 (RVs launched on targets of every information source) restored as written on
  16 December 2026 (commit c782075 reverted on the documentation): MVP_progress, the roadmap, the RTT specification
  (section 6.1), the design reference, the working notes; KVL-1..4 stay dropped, folded into the RV lots; RTT-5b stays
  done (the RV launch during the play exists through DW-4 / DW-5, its target on a radar track is RV-3 / RV-5). To be
  carried out by another agent, starting with RV-0 (framing with the user, values asked).
- RV-0, 17 December 2026 (user, the framing of the RV lots answered before any code): the radar -> RV guidance
  feed is periodic, at each multiple of `datalink.rv_period_s` 1 s [V] the radar engine publishes the state of every
  engaged track (a target of a launched RV), the D2/D4 event-driven downlink unchanged; its latency is
  `datalink.latency_s` 0 s [D], a state consumed as soon as received and extrapolated to the consumption instant by
  the tracker's own prediction (the D4 amendment), so no dedicated latency and no truth re-computation against the
  truth's 10 s lead (the RV-3 hard point); a lost target track: the RV keeps guiding on the last estimate extrapolated
  at constant velocity, self-destruction `rv.lost_selfdestruct_s` 60 s [V] after the track's drop without
  reacquisition (ballistic fallback and immediate self-destruction rejected); truth targets only in the TRUTH view
  (debug, tests). Written in Realtime_truth_specification.md 6.1 (RV-0 decisions, RV-0.1 to RV-0.4), MVP_progress
  (RV-0 done); nothing coded.
- RV-1, 17 December 2026 (user's lot of 16 December, coded after the RV-0 framing): a launch's target may be a
  reference {"source": "truth" | "track" | "manual", "id"} in launches[] and in the live launch event; a plain name
  stays a truth target (the test scenarios unchanged, G10). `scenario.target_ref()` is the single resolution point
  (a plain name is ("truth", the name)); a truth id passes the same checks as the plain name (the launcher itself and
  its own RVs refused, an unknown id refused, `rename_refs` follows a rename); "track" and "manual" are refused by
  validate, reserved for RV-3 / RV-8; the live event is checked through `live_events.check` -> `scenario.validate`.
  The truth source is kept bit-equal (the record's target the resolved id, the propagation unchanged; no MODEL_VERSION
  bump, the cached cases invalidated by the truth/ edit all the same). Tests (fast, named):
  test_rv_launches_target_reference_format, test_rv_launch_truth_reference_is_bit_equal_to_a_plain_name,
  test_live_launch_event_carries_a_target_reference.
- RV-2, 17 December 2026 (user: RV-2 alone first, then RV-3; the framing answers of RV-3 taken already: a track
  target's id an integer number, the RV waiting for the track to exist; a lost track's behaviour (last estimate
  extrapolated, self-destruction after rv.lost_selfdestruct_s 60 s) left to RV-4): the RV guidance reads a supplied
  target state. `World.set_target_supply((kid, t) -> (r_km, v_kms) | None)` and `World._tgt_states` sample the
  targets' states at each sub-step start: a truth target's state is a copy of x (bit-equal, no MODEL_VERSION bump),
  a supplied one (its launch's source "track", `rv_ext`) comes from the supplier, held over the sub-step (as the
  truth target's was), extrapolated between updates by the supplier itself (RV-3: the radar's estimate carried to t
  by the tracker's prediction); an RV whose supplied target is unknown at t is held, nose kept, no PN. The numba
  kernels (`_rv_one`, `rv_control_all/par`, `_pn_one`, `pn_update_all`, `pn_step`) take target state arrays and
  known flags instead of the truth index; `pn_command_x` (RK4's compiled step and the numpy `_accel`) serves the
  supplied targets, the truth index paths untouched; the editor's preview excludes the supplied targets (approximate
  anyway). Cached cases invalidated by the truth/ edit. Test (fast, named):
  test_rv_guidance_on_a_supplied_target_state.
- RV-3, 17 December 2026 (user's lot of 16 December, the framing answers of RV-3 applied: journal rv.* v18, the
  engaged tracks the ownship's RVs in flight, the end-to-end test built in test code): the radar -> RV guidance feed
  in service. The tracker publishes a "state" message per engaged track at each CMS cycle (the 1 s absolute grid:
  the same instant in both engines, so the same messages played and headless; the D4 extrapolation, _state_msg
  shared with the data link's); the engaged set (the targets of the ownship's RVs in flight, read from the truth)
  is pushed by the sim before each engine stretch, in the Player and in the headless run. The truth consumes the
  feed through the RV-2 target-state supplier: sim/rv_link.py RvPicture answers the latest message sent by
  t - sim.stream.lead_s (the truth's lead over the radar), extrapolated to the radar's instant t - lead_s at constant
  velocity (the tracker's state prediction model; the truth's t and the radar's t - lead_s are the same physical
  instant, so no lead is added to the carried velocity; the hard point of the lead settled without a latency nor a
  truth re-computation, RV-0.2);
  no "drop" in this step: a lost track's last state goes on being extrapolated (RV-0.3, the self-destruction and the
  track's life are RV-4). validate() accepts a launch's {"source": "track", "id": the integer track number} with no
  existence check (the RV waits for the track to exist, as for an RV before its launch); "manual" stays reserved
  (RV-8). New value datalink.rv_period_s 1 s [V]; radar journal v18 (rv.*); MODEL_VERSION 6.67.0 (the tracker
  changed; the cached cases invalidated). Tests (fast, named): test_rv_feed_messages_played_equal_headless,
  test_rv_picture_freshness_and_extrapolation, test_rv_engaged_own_rvs_in_flight.
- RV-4, 17 December 2026 (the target track's life; the RV-0.3 behaviour implemented): the feed sends a "drop"
  when an engaged track ends — merged_into the kept track at a merge (M4: the RV's target follows the kept
  number), else -1 (lost, dropped, out of the DI); an ORT's transition too (an ORT is never a target). The drop
  rides the feed whatever DATALINK UP (the ship's own RVs are fed). The world's side (sim/rv_link.py): RvPicture
  redirects a merged track's queries to the kept number (the alias chains followed), arms the self-destruction
  on a drop with merged_into -1: the last state goes on being extrapolated at constant velocity (RV-0.3) and
  the RV self-destructs rv.lost_selfdestruct_s (60 s [V]) after the drop, the truth's clock carrying the lead
  (t_drop + sim.stream.lead_s + 60 s); a "state" newer than the drop cancels it (D10: a reacquisition takes the
  number back). The truth (truth/propagate.py): a new per-row array rv_t_sd (in the checkpoints' state), the
  lost callback beside the RV-2 supplier (World.set_target_supply(supply, lost), kept and re-set on a stream
  rebuild); at each sub-step the launched track-guided RVs whose deadline has come are deactivated (a PN-done
  RV is ballistic to its impact: excepted), the record gains self_destruct_time_s. RvSource.engaged feeds the
  kept number and leaves out the self-destructed; RvSource.lost answers the deadline. New value
  rv.lost_selfdestruct_s 60 s [V] ([rv]); radar journal v19 (rv.kind, rv.merged_into); MODEL_VERSION 6.68.0
  (the tracker changed; the cached cases invalidated). Tests (fast, named):
  test_rv_picture_merge_alias_lost_and_reacquisition, test_rv_source_merge_selfdestruct_and_engaged,
  test_rv_feed_drop_on_track_end, test_rv_lost_track_self_destructs.
- RV-5, 17 December 2026 (the launch UI): the launch dialog is one functional window (the "UI only" mode is
  gone). Its targets are grouped by source: the live radar tracks first — a track item's data the target
  reference {"source": "track", "id": the tracker's number} (RV-1; the shown name the track's T-name, the
  number the reference) — then the truth bodies (a plain name as the item's data, as before: the pre-existing
  tests unchanged), a separator between the groups; the truth group only when the TRUTH view's key is on
  (RV-0.4, debug); the manual group stays RV-8. A track's right click — in TAC DISP and in RADAR DATA (the
  gate widened from TAC DISP to the radar's tracks shown) — offers "Launch RV at T0xx", greyed while the
  Player does not offer launches or no round is left (KVL-2, launch_dialog.rounds_left); the entry chosen
  emits the track's number and the launch window opens on the live tracks with the clicked one preselected
  (the panel's open_launch_tracks; one window at a time, a second call brings the open one forward); Apply
  requests the same live launch as a truth body's, the target the track's reference. The multi-track box
  menu's launch entry is removed (a launch has one target, the single track's menu launches). The truth
  object's right click "Launch RV at <object>" is unchanged (DW-4 L1). No MODEL_VERSION (UI only, no radar
  model change, no new value). Files: ui/common/launch_dialog.py, ui/common/live_events_panel.py,
  ui/common/sim_view.py, ui/gui/player_window.py. Tests (fast, named):
  test_launch_dialog_track_targets_grouped, test_launch_track_entry_in_tracks_right_click,
  test_open_launch_tracks_functional.
- RV-3 fix, 17 December 2026 (user's on-screen check: RVs launched on a radar track were not guided toward the
  target, while a truth target worked): three defects fixed. (1) `sim/rv_link.py RvSource.engaged` stopped feeding
  a track as soon as `rv_record()["miss_distance_m"]` was not None, taking it for the end of the PN run; in
  `truth/propagate.py`, `miss_km` is the running closest approach updated from the first step `pn_on` is True (at
  the end of the pitch-over, still hundreds of km out), so the feed stopped seconds after launch and the RV went on
  extrapolating the last state at constant velocity. `LiveSim.rv_record` now exposes `pn_done` and `engaged` tests
  it. (2) `RvPicture.state` extrapolated the message only to `t - sim.stream.lead_s` (the radar's instant), leaving
  a 10 s lag on the truth's clock; per RV-0.2 it now extrapolates to the consumption instant `t`. (3) In
  `ui/common/radar_process.py`, the display's look-ahead stream `look` (whose shared record the Player shows) was
  never given `set_target_supply`, so its track-guided RVs stayed held; it now shares `rv_src.supply` / `rv_src.lost`.
  (4) On the user's re-check (NE0007 launched on NE0006 in TEST_MOON_MASS_RAID, never converging), reproduced headless:
  the feed only published engaged tracks, so at a live launch the truth's 10 s look-ahead rebuild had no state of the
  target track (`t_s <= t - 10 s` did not exist yet) and the RV burned its whole 12.2 s motor blind along its ejection
  axis. `TrackManager` now keeps a 12 s ring buffer (`RV_HIST_LEN`) of every non-ORT track's 1 s states, flushed on
  engagement, and `RadarPlayer.prime_rv_feed` pushes it before `world.stream.inject`; `RvSource` resolves the target
  track from the live scenario (`scenario_getter`), not the stale truth view. On TEST_MOON_MASS_RAID the RV now
  pitches over right after launch and closes on its target (~1.4 km/s).
  Truth targets are unchanged. MODEL_VERSION 6.68.1. Tests (fast, named): test_rv_engaged_own_rvs_in_flight (running
  miss distance vs pn_done), test_rv_picture_freshness_and_extrapolation, test_rv_picture_merge_alias_lost_and_reacquisition,
  test_rv_source_merge_selfdestruct_and_engaged, test_rv_feed_history_covers_the_truth_lead, and the new end-to-end
  test_rv_guided_on_a_manoeuvring_track_feed (LiveSim + RvSource, radar 10 s behind the truth, target manoeuvring at
  t = 25 s: fed past pitch-over, miss < 10 m); RV-1..RV-5 fast tests passed.
- RV-3 residual defect, 17 December 2026 (user's second on-screen check: the KVs still did not guide): the root
  cause was `RvPicture` keeping only the latest message of each track. Whenever that message was newer than
  `t - sim.stream.lead_s`, `state()` returned `None` instead of using the previous message, so the RV alternated
  between a known target and a held target. `RvPicture` now stores the dated messages and selects the latest one at
  or before the cutoff. `RvSource` resolves engaged tracks and RV targets only from the ownship's launch log (no
  `Truth.rv` read, no truth-based cut-off), and the headless replay injects live events when the radar reaches
  them, after priming the track's history. Verified on TEST_MOON_MASS_RAID with the real `RadarPlayer` and with
  `sim/radar_run`: 4 RVs on a track at 30 s (pitch-over 32.08 s, +5.33 km/s closing at 90 s) and at 75 s (77.08 s,
  +5.36 km/s at 135 s); the headless run gives the same pitch-over at 32.08 s. MODEL_VERSION 6.68.2. Seven targeted
  tests passed (feed freshness, launch-log engagement, merge/loss, lead history, played=headless feed, manoeuvring
  supplied target, lost-track self-destruction). The on-screen check remains for the user.

### 17 December 2026 -- Player code audit and fixes (user: "Faire une analyse complète de tout le code du player", then "Tout corriger, via des sous-agents")
- Audit by six read-only sub-agents (UI shell, sim_view, 3D rendering, live radar chain, truth / sim chain, dead code):
  obsolete code, performance, correctness, structure; the truth / sim report is kept as
  Documentation/Working_notes/audit_5_truth_sim.md (added by the user).
- Fixes by sub-agents, each owning its files (first pass static only, second pass with named fast tests run one at a
  time under a shared lock, user authorisation of 17 December 2026). The truth / sim fixes (audit_5) were stopped by an
  API safeguard and are left to the user, by hand: RV guidance independent of thread timing (feed coverage), headless
  side of the live-manoeuvre trigger (sim/radar_run.py, set_change_instants after each inject), Oracle.scoring off in
  the Player, Singer vectorised if bit-equal, sky_at on bodies only, memory bounds of an endless play, constants
  (cells, THIRD_BODY_STEP_S, _PLANET_J2 disagreeing with [sim.planets].j2), dead code.
- Radar chain (bit-equal unless said): track snapshot built only for the last step of a tick; tracks cross to the
  display as one float array plus the changed slow fields, beams as about 9 numbers per look (the display rebuilds the
  same objects); truth lists built outside the lock; RV feed history kept raw, ship state once per instant;
  live_pointings / revisit_keys / pointing loops vectorised; scheduler frames and dwells no longer used retired in
  adopt (bit-equal checked on TEST_MOON_RV_MANOEUVRE over 140 s with the background sky off: dwells 141 179 -> 9 262);
  memory bounds (jobs, slots, pauses in the Player only, look_info trimmed by half); workers started before the start
  update. Behaviour changes (MODEL_VERSION 6.69.0): live manoeuvres and attitude events trigger the real-time model's
  ship check; a failed ground-gate sky sample is retried and logged instead of cached as no surface; the world's RV
  target supply set before its worker starts; ReuseMeter keyed on the scheduler generation (it was keyed on a
  plan_gen nothing set: costs never refreshed after a hot update; looks -1.3 %, detections 752 -> 695 on the check
  scenario). LiveLoad's cost cache refreshed after a hot update (RADAR STATUS loads). The display look-ahead re-taken
  when new RV feed messages arrive (RVs guided on fresh data, self-destructs honoured). radar_layer: old shared-memory
  readers released, t without side effects (pump()), non-blocking stop. The Player's model menu shows only the
  real-time model.
- Display: sim_view split into the ui/common/simview/ package (14 mixins, 7 helper modules; SimView API and every
  imported name kept, bytecode of every moved function identical); grow_run incremental, caches keyed on the record's
  generation, states_at on the rows needed; one SymbolLayer for the three views; one render dispatcher per plotter
  (camera_util.render_hub); renderer-observer leaks closed (dispose); planet dots one persistent actor; symbol files
  checked once per set; vtk_font no longer walks the scene every render; rotation tick 8 -> 16 ms with coalesced
  renders; Info table and slider repaint cached; event filters test the event type first, Polish moved to the proxy
  style; radar display reset on stop / seek / model change / new file; Saturn rings, untextured planet, track / truth
  symbol name clash fixed; the Player no longer imports the Mission Preparation (ui/common/look.py, app_boot.py);
  PlayerWindow.__init__ split; launch dialog preselection and live rounds count; one CalcWorker; dead lock code of the
  Mission Preparation removed.
- Dead code removed after whole-repo greps (sim_view workers and hidden Propagate button, 12 sector-mesh functions of
  radar/rf/geometry.py, detection quantile helpers, calibration.lookup, optimizer._range_cached,
  ConfirmManager.pending_cycles, unused imports); 49 orphan .pyc deleted; rt/library memory cache bounded (LRU 64).
- radar_system.toml: 57 keys added, all equal to the former code literals except tool.display.mouse_turn_tick_ms 16
  (was 8) and tool.display.sim.path_stride_regrow 1.25 (new); tool.display.sim_auto_max_cells removed (unused). Seven
  keys went into [tool.loop] (value-stamped: stamped caches recompute): their move to a tool.display sub-section is a
  pending user decision, as are perf_log (true kept), the stagger / hold keys without effect, P11, the drift meter,
  legacy/, alarms_panel and the classic look.
- Tests: named fast tests of every area passed, except test_sim.py::test_sim_view_offscreen (no terminal-guidance
  event: t_pn_start_s not finite, truth side, left to the user); outdated tests fixed (test_hand_over_between_faces,
  test_rt6b_player_and_headless_adopt_at_the_same_instants and the slow test_rt6_player_checks_at_the_same_instants_as_headless
  spacing, fake clicks without GetShiftKey / GetControlKey, test_every_parameter_is_read_by_the_code imports). Found:
  the default background sky makes radar runs differ from one run to the next (to investigate). All cached test cases
  invalidated. On-screen checks by the user pending (scratchpad fix reports list them).

**18 December 2026 -- decisions after the Player audit (user: apply the suggested ones)**:
- The 7 keys of [tool.loop] (rate_window_s, track_window_s, beam_keep_s, recent_looks_max, pace_window_s, track_vr_open_sigma_kmps, cal_processing_cost) moved to [tool.display.loop] (outside the values stamp: stored plans stay valid); readers radar/loop/player.py, track.py, live_load.py and the test_physics comment follow; values unchanged.
- P11: UplinkSource.messages_to (sim/datalink.py) calls states_at once per period instant (was three) and reuses the previous instant's existence mask; same values, not run yet.
- Kept as they are (no change): perf_log = true, path_stride_regrow = 1.25, the stagger keys and dead radar_model constants, the drift meter, legacy/, alarms_panel, the classic look, the Mission Preparation pause menu.

**18 December 2026 -- second truth / sim audit fixes (user: apply the strategy, MODEL_VERSION 6.71.0)**:
- Confirmed ORT reassociated with another own-RV link: cms/cms.py rewrites the ("lnk", number) key when the confirmed association changes; radar/loop/track.py compares the complete ort_info, so a link-number change emits an ORT event without a duplicate event when the text is unchanged.
- UplinkSource keeps the link numbers present at the previous period instant in _alive. Removing a sender from the scenario now emits one deterministic drop, including after a seek/replay; the normal existence drops are unchanged.
- Scenario validation consumes the declared launch-cell inventory in launch time order and rejects a launch that asks for more rounds than remain. An unknown cell in propagation is guarded explicitly (rv_cell = -1) instead of crashing.
- RV guidance feed: StreamWorld.rv_over supplies only already-reached ends from the current truth (impact, self-destruction, or PN done), and RvSource.feed_horizon gates only RVs still in flight. The tracker's engaged set is deliberately unchanged; the callback never reads future truth.
- Self-destruction ends existence: states_at_many masks an RV at and after self_destruct_time_s, including between the last valid record and the first NaN record.
- Guard for the RvSource target cache: the cached (track number, launch reference) is validated against target_ref on reading, so an in-place target edit cannot leave a stale target.
- Tests: the targeted tests in tests/test_rv_strategy.py and the selected regressions passed; the full suite was not run.

**18 December 2026 -- follow-up of the second audit fixes (user: resolve the four reserves, MODEL_VERSION 6.71.1)**:
- StreamWorld.rv_over reads t_impact, rv_t_sd and pn_done of the one RV asked instead of building rv_record() of every RV (feed_horizon asks once per launched RV: quadratic on a salve); same values, a self-destruct counts only once reached.
- The feed horizon counts per RV (in_flight), so one RV ending releases the barrier only when no other RV, even on the same track, is still in flight; tests added for two RVs, two RVs on one track, a RV not yet launched, an unknown end.
- LiveSim._launch_place: an unknown cell (block not +/-1, cell outside the block) is treated as no launch, as a cancelled one; the only behaviour change of the version, limited to a case that was an error, hence the bump.
- tests/test_track.py _bare_tm builds the TrackManager with its constructor: the former hand-set attributes lacked rv_link / rv_engaged / _rv_hist (RV-4), so any end of track through it would fail; kept.
- Tests: tests/test_rv_strategy.py (12) and test_track.py::test_duplicate_tracks_merge_keep_older, ::test_parallel_objects_not_merged passed (14, 0.2 min); the full suite was not run.

**19 December 2026 -- track log: the faces' load (user: option 1, the three proposals accepted wholesale; no MODEL_VERSION change)**:
- Purpose: tell whether the track losses of TEST_MOON_MASS_RAID (hostile TWS tracks lost in bursts at 561, 577, 587-593 s) coincide with a face's shedding (P5 then P4) or a starved Ku update flow. Hypothesis not proven.
- ui/common/track_log.py: TrackLog.load(step, thermal status) called with each engine step by the wrapper of radar_process.py (the same hook as the tracker events); one `#LOAD` comment line per period in <work file>.track_events.txt: tracks live by mode (tws / ku / other) and, per face, S and Ku search looks, S and Ku confirmation looks, Ku track updates, looks lost by rotation, loop buffer fill, shedding level reached. Comment lines: the former reader of the events skips them. Switched with tool.display.perf_log (off: nothing written).
- Values, all [D] in [tool.display] (no cache stamp, no fingerprint): track_log_load_period_s 1.0 s; track_log_diag_window_s 5.0 s (window before a loss in tools/track_loss_diag.py, `--load-window` overrides). tools/track_loss_diag.py prints, for each loss, the highest shedding level, the buffer fill and the Ku update / S search rates of the window, the losses by mode and level, and the seconds of the run by level.
- Nothing in radar/, infra/, cms/ or the test missions changed: no cached case invalidated. Checked by a dry run on a fake step (three periods written, the diag reads them); no test run, no replay yet: the user replays TEST_MOON_MASS_RAID from the Player, then the diag is read together.
- Next, depending on the reading: keep a lost hostile track's identity on re-acquisition under a new number; protect the TWS revisit from shedding; merge tuning (findings A / B of 18 December 2026).

**19 December 2026 (later) -- track log: result of the first replay and the TWS loss measure (user: yes, the three fields; no MODEL_VERSION change)**:
- First replay with the LOAD lines (296 s, 319-614 s): no shedding (level 0, buffer 0.00 every second, to be confirmed that player.thermal() is fed in the real-time model), S search looks flat about 765 per face and second, Ku updates 38 to 86 per second: the shedding hypothesis is not supported. 36 real losses (21 TWS, 15 Ku), 26 re-opened under a new number, 20 with a known (hostile) identity lost: 15 TWS, 5 Ku; 219 of 230 merges in Ku.
- Rule read (radar/loop/track.py _cms, line 849): a TWS track is lost when t0 - t_assoc > track_misses_lost (3) x rr_target_s of its volume (S01 2 s: 6 s; the plan serves S01 at 1 s); t_assoc is reset by an associated S plot (associate: ONE track per plot, the nearest whose gate holds it), a Ku update, and by a Ku -> TWS mode change (_set_mode). The key's text says revisits, the code counts time against the asked period.
- New measure (ui/common/track_log.py, tools/track_loss_diag.py): a `#LOSSX` comment line after every TWS loss: time since it entered TWS and from what, idle time, S detections of the idle span in the track's beam and in its range gate (from the tracks' states and the S detections kept track_log_det_keep_s 10 s, states every track_log_hist_dt_s 0.5 s, both [D] in [tool.display]), and what became of them: taken by another track (numbers), known plot, sent to a confirmation, none. The diag tool prints each loss and a summary (no detection near the track / in the beam but out of the gate / taken by another track / known). The gate is approximated (GATE_SIGMA sigmas or MERGE_HPBW beamwidths of the track's state at the detection's instant, no manoeuvre envelope).
- Nothing in radar/ changed; no test run, dry run on a fake step only. The user replays TEST_MOON_MASS_RAID; the reading follows.
- Second replay (19 Dec 2026, 13:29, to about 650 s): 99 TWS losses with a #LOSSX line, up to 610 s the same counts as the first replay (22 TWS, 15 Ku). All 99 TWS tracks had entered TWS from Ku (4: re-acquired) 6.9 s before the loss (median; 4 re-entries later at 40-118 s): the Ku -> TWS mode change sets the rule's clock (track.py _set_mode), and 6.9 s later, with 390-700 updates behind them, they are lost. 44 of 99 had no S detection within their beam gate in that time; 47 had detections in the gate but their outcome column is NOT valid in that file: the first version of the measure copied the detection's job / track at its step, set later by the radar's decision (detect), so every outcome read 'none'. Fixed the same day (the Detection object kept, read at the loss); that replay must be redone for the outcomes. In that replay every identity stayed 'pending' (1 identity event against 121 in the first): not comparable for the identity, cause not looked for.

**19 December 2026 (evening) -- where the engine's machine time goes, and the first compiled kernels (user: "log where the machine time goes", then "advance on your own on every point of interest"; no MODEL_VERSION change, values equal to the bit)**:
- Measure: ui/common/engine_sampler.py (new; started by radar_process.py when tool.display.perf_log is on, [tool.display] perf_sample_ms 10.0 and perf_sample_top 25, both [D]): a stack sample of every thread of the engine process, the CPU of the threads and of the child processes, <work file>.engine_profile.txt; Timed sections engine.round / step_pack / take / flush_tracks / beams / uplink / trk_encode / plan_check / plan_ready in the player's perf log. tools/rt_play_probe.py (existing) plays a scenario without the GUI.
- Fault found on the way: radar_process.main_entry ended the process with os._exit(0) after an exception left run(): no trace, the display waited for turns that never came; the exception is now written to stderr and sent as an "error" message.
- Reading, TEST_MOON_MASS_RAID at x100 asked, 120 s of wall time: x2.7 on average (about x2.1 when steady, 326 s of scenario played). The engine's main thread holds one core at 100 %; the truth worker (94 % waiting) and the drift meter (95 %) are not the limit. In the main thread: Oracle.look 30 % (the RCS 27 %: aspect, dbsm and spread_db on arrays of ONE element, a dozen numpy calls each), Oracle.candidates 12 %, the judge (mean_snr_db, beam losses) 9-12 %, confirm.offset_dir 9.5 %, Navigation.many 9 %. Cause: per-call numpy overhead on one to three numbers, not the arithmetic.
- Not a lever: limiting numba / OpenBLAS to 4 threads (pace unchanged; the process shows about 1000 s of CPU in about 100 native threads: spinning, not measured further); sys.setswitchinterval(0.5 ms) (no gain, removed).
- Kernels (numba, each checked against the former code on random inputs, zero differing value): Table.scalar (aspect + dbsm + spread_db: 120 000 cases, 102 -> 2.5 us), rcs_truth.interp_unit (class table, 100 000), Oracle._cand_kernel (the pre-filter in one pass, 12 000 looks, the numpy chain kept under CAND_KERNEL = False as the fallback and the reference), outcome._off_kernel and _loss_scalar (130 000), confirm._offset_dir_kernel (100 000), Navigation.matrices + RadarInputs.nav_matrix_many (the Ku looks' rotation without the states nobody reads; INTERFACE_VERSION not bumped, optional field).
- Tests: 11 named tests passed (test_loop oracle x3, test_sim rcs x3, test_pointing nav_many, test_confirm x3, test_track ship_turn); the full suite not run; the cached cases are invalidated by the edits in radar/, truth/ and radar_system.toml (about 70 min).
- Gain: by the profile the main thread's work falls by about a third (Oracle.look 30 -> 17 %, candidates 12 -> about 2 %, Navigation and the judge down); by the pace measured it is NOT established: two runs of the same code differ by 40 % (260 s and 361 s of scenario in 90 s), the five runs after the changes average 293 s against about 265 s before (+10 %, inside the noise). A fixed-work benchmark (engine CPU per scenario second on a given window) is needed to say more. The x100 asked is out of reach by these steps alone: what is left is spread over _emit, _instants, Pointer.turn, detect, _take (6-10 % each); next lever: batching the looks of a round (the RNG order and the early end at the first confirmation must be kept) and a thread per face.

**20 December 2026 -- track losses of TEST_MOON_MASS_RAID: causes read and three remedies (user: "a track lost in S but seen in Ku must be held in Ku", then 2 and 3 accepted wholesale; MODEL_VERSION 6.72.0)**:
- Log: ui/common/track_log.py writes `#CHG` (every level / mode change with the CMS score) and `#LOSSK` (a Ku loss: idle, misses, manoeuvre age, sigma, last level change); tools/track_loss_diag.py prints them. Third replay (35 real losses: 19 TWS, 16 Ku; 24 reopened under a new number, all with a known identity; no shedding).
- TWS (19): the score falls to 0.27-0.33, the track passes from L4-L5 to L3 and Ku -> TWS in the same cycle (salvos of identical RVs together), S does not see it, and 6.9 s later `_cms` loses it (3 x rr_target_s of S01). Several tracks swung 0.85 / 0.52 within a second before.
- Ku (16): 8 with 0 missed updates, 0.4-0.6 s after an update (424-722 updates), lost at sigma 0.61-0.77 deg against 2 beamwidths = 0.61-0.63 deg (13.5-14 GHz): the period is not the cause (an earlier reading in the session was corrected); the steady sigma sits at the threshold (why not established: range closing or manoeuvre noise). 5 others: 3 missed updates after a manoeuvre (the intended rule); 4 young tracks (1-3 updates) and 2 with none: not treated.
- Changes, all [D] in radar_system.toml: (1) tool.loop.track_ku_fallback true + track_ku_fallback_return false (a TWS track with a Ku update stays in Ku, Track.ku_hold, for its life; a track never seen in Ku is lost as before; the operator's Prohibit AT still wins); (2) tool.loop.track_lost_fresh_periods 1.0 (not lost on its covariance alone within one period of its level after an update; 0 = as before); (3) threat.hold_down_s 5.0 s (a level goes down only when the lower level has held that long, cms/cms.py down_since; up at once; 0 = as before). Offline estimates (cost_estimate, tracking.py) keep the stateless level_of.
- Tests written, NOT RUN (asked first): test_track.py::test_a_track_updated_lately_is_not_lost_on_its_covariance_alone, ::test_a_track_seen_in_ku_and_lost_in_s_falls_back_to_ku, ::test_a_level_goes_down_only_after_the_hold. Every cached case is invalidated (radar/, cms/, radar_system.toml). Next: the user replays TEST_MOON_MASS_RAID, the diag is read again.

**20 December 2026 (later) -- class confusion RV / decoy: the RV of the CMS library (user: A alone, values accepted wholesale; MODEL_VERSION 6.73.0)**:
- Measured (TEST_MOON_MASS_RAID replay, #CLS lines, 5022 samples, 361 tracks, own RV tracks left out; the scenario holds no decoy, the ships are classed right at once): DECOY the most probable class in 56 % of the samples, RV 30 %, SHIP 7 %, GENERIC 4 %; the same RCS (S -2.8 dBsm, Ku +1.8) under RV and DECOY; the RV share by minute 18 / 34 / 66 / 45 / 24 / 14 / 23 %; only 122 tracks of 361 never change class.
- Cause: the library RV = -8.7 dBsm base + the aspect table's mean 11.4 dB = 2.7 dBsm, spread 4.9 dB, fluctuation SW3/4 (3.5 dB); FR_truth.npz: nose within 1 deg S -2.8 to -2.9 dBsm (sdV 0.3 dB), Ku +1.1 to +3.9 dBsm (peak, falling to -1 dBsm beyond 2 deg), sphere mean -10.2 dB; the guided RVs show their nose. The decoy (-8.7 dBsm, fluctuation 0) is nearer the measured RV than the library RV in the fluctuation, which decides.
- Ku gap checked: not the radar's estimator (bias +0.7 dB at 13 dB SNR, nil above 16 dB, large only below 10 dB where Pd < 0.1), but the nose peak of the table within 1 deg.
- Change: cms.class_rv_s_dbsm -2.8, class_rv_ku_dbsm +1.8, class_rv_sd_db 2.0, class_rv_fluct_s_db 0.3, class_rv_fluct_ku_db 1.0 (all [D], cms/cms.py class_library for the class RV only; the radar model's RV unchanged). A RV not pointing its nose at the radar is less well classed (B, aspect from the track's velocity, not coded). C (a least number of looks before judging) to be proposed next.
- Checked by hand: the measured RVs (S -2.8 / sd 0.4 / Ku +1.8) classed RV at 0.89 from one look, 0.96 from three; -8.7 dBsm still DECOY. Test written, NOT RUN (asked first): test_track.py::test_a_guided_rv_seen_nose_on_is_an_rv_and_a_decoy_stays_a_decoy; the two tests reading the library (test_track.py lines 235, 733) to run with it. Cached cases invalidated (cms/, radar_system.toml).

**22 December 2026 -- optimisation pass, sections 1 to 5 (user: review, then "apply 1 to 6 autonomously, stop at a major decision point"); no model change, no MODEL_VERSION bump**:
- Tracker and detail: Documentation/studies/Optimisation_pass.md. Not committed (the tree also holds the uncommitted work of 20 December in the same files).
- Engine process: numba's parallel kernels run on OpenMP, whose threads spin after each call; the truth streams' and the drift meter's short calls kept the pool busy (TEST_MOON_MASS_RAID at x10, 32 logical cores: 102 threads, 882 s of process CPU for 62 s of play). Now the streams run the serial kernels (sim.stream.parallel_kernels false [D]) and the drift thread one numba thread: 9 threads, 45 s for 43 s of play, the same bits. tool.process.omp_wait_policy [D] left empty (PASSIVE costs about 0.1 ms per short parallel call; not measured on the exact calculation).
- Engine thread, equal to the bit: sure-miss test before a track gate (TrackManager._gate_far, 200 000 random cases, no answer changed); the tracker's ship state without the attitude (Navigation.states); mean beam losses and Ku waveform kept; no minimum sleep after an overrun turn.
- Play start: the display's seek at "ready" no longer rebuilds the engine and its start plan (answered in 0.1 s).
- Display (NOT seen on screen): repeated frames not drawn again (tool.display.sim.repeat_frame_max_s 0.25 s [D]), pyvistaqt's 5 Hz render timer off (tool.display.sim.auto_render_hz 0 [D]), sections view.pump / view.grow / view.repeat.
- Exact calculation, equal to the bit: the track miss chain drawn for the main scan group only; doppler_residual cached without phase_var (864 cases equal); mission_synthetic_mix computed with and without the pass: every value equal.
- Left for the user's decision: the Ku budget memo and the sky cache (their check is the full pass of the test cases), the track snapshot per tick, every model simplification of section 6.
- Tests: 17 named fast tests passed; 3 of test_track fail with the 20 December work alone (a second track opened at 21.95 s; they pass on 172e029): not from this pass; the full suite not run, every cached case invalidated.
- Section 6, model simplifications (user, 22 December 2026: "work alone with the recommended values, measure the difference with the current model at the end"): each candidate's ceiling measured first; none pays, none is active, the difference with the current model is nil. Third-body threshold coded (sim.third_body_min_accel_mps2, sim.third_body_extent_km [D]) and left at 0: 3 to 22 % on the propagation for 0.001 to 1 mm (two guided RVs 184 and 113 mm). Fine RV step, coasting step: the RK4 is 15 to 20 % of the propagation. Sky 4.8 to 6.6 % and clutter 0.5 % of the exact calculation (mission_sky_demo).
- Found by those measures, equal to the bit: each (volume, frequency) task always sent to the same worker process (optimizer.submit_sticky, tool.optimizer.sticky_workers 16 [D]): mission_synthetic_mix exact 165 s -> 111 s, 7957 values equal to the tree without this pass; ReuseMeter.loads without its per-volume part for the re-plan check. The Ku budget memo dropped (9 tasks of 54 repeat).
- Tests after these: 9 more named fast tests passed (test_rt, test_loop, test_sim x5, test_physics, test_stream).
