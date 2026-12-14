# Progress of the exact calculation (Radar Mission Preparation)

Requested by the user on 6 December 2026: the progress bar of the exact calculation in RMP rebuilt on the model of the
SER calculator (`SER_CALCULATOR/run_all.py` Tracker, `ser_gui.py` show_progress): a precise description of each step,
the bar moved by the completion of parts of the work.

## 1. Purpose, inputs, outputs

- **Before**: the bar counts finished sectors only (2 sectors: two jumps), then turns "busy" for the whole mission-level
  passes (global optimisation, allocation, reallocation, relief, peak, saturation, redundancy, verdict), with no weight
  and no time left.
- **Inputs**: the events of the calculation (`radar.plan.optimizer.run`): a sector starts, a batch of candidate frequencies is
  evaluated (coarse centres, fine centres, beam spacings), the sector's plan is built, the sector ends; each
  mission-level pass starts and ends. The durations measured at the last calculation.
- **Outputs**: the bar of RMP (fraction, step and sub-step, elapsed time, time left) and a progress file next to the
  mission, read the same way by a calculation run outside the interface (command line, tests).

## 2. Decisions (user, 6 December 2026)

| # | Decision |
|---|---|
| P1 | Weight of each part of the work = its **last measured duration** (per sector and per mission-level pass, kept in a file); a sector never computed: an estimate from its size (domain, range, targets), scaled by the speed seen on the others. |
| P2 | Grain inside a sector: **the candidate frequencies** (each batch evaluated: coarse centres k/N, fine centres k/N, beam spacings k/N) **then the plan** (waveform set, tracking, bins). |
| P3 | **Time left** shown ("about X min left"), corrected by the speed measured during the calculation. |
| P4 | **Progress file** written next to the mission (step n, elapsed, part running), as the SER calculator's `progress_run_all.txt` and the N3's step counter. |

Rules taken from the SER calculator: the bar never goes backwards; inside the part running it moves at the measured
rate, never past the end of the current sub-step; a part that ends sets the bar to its end.

### 2.1 After the run of 6-7 December 2026 (the user)

A run of TEST_MOON_RV_ATTACK computed the saturation table while the user had not ticked its case (cause not reproduced: only
the case writes the key, and the files and a fresh RMP have it off), Cancel did nothing and the modal dialog blocked
the menus; 5 hours of computation were lost in the day. Decisions:

| # | Decision |
|---|---|
| P5 | **Cancel works**: the dialog no longer comes back after Cancel ("Cancelling..."); the calculation checks the cancel in every assembly and every iteration of the long passes, so that it stops within one assembly |
| P6 | **Non-modal dialog**: RMP stays usable during the calculation (the mission computed is a frozen copy); a second calculation and closing the window are refused while it runs |
| P7 | **Resume after an interruption**: every part of the work is saved to disk as soon as it is done (each sector, each mission-level pass, each pass of the global optimisation, the relief's run with its own parts); a new run of the same mission resumes after the last part done; the result of a resumed run equals the one of an uninterrupted run (test). Stored **next to the mission** (`<mission>.checkpoints/`, the tool's folder for a mission not saved, excluded from git); valid only for the **same mission signature, parameter fingerprint and model version** (else the run starts again from the beginning); **deleted** once the calculation has ended and is kept |
| P8 | **The options of the calculation shown from its start** (in the dialog and the progress file: saturation table ON / OFF, diagnostics), so that a wrong option is seen in the first second |
| P9 | The bar **set on the measured durations** (a pass never measured for a mission: the median of the same pass measured on the others; a mission never computed expects the passes of the last calculation) and **counters inside the passes** (the sections of each assembly, the volumes re-planned, the iterations of the reallocation, the pairs of the relief and redundancy) |

## 3. Design (to be validated with the tracker)

- `infra/progress.py` (new, no interface): the events written as short lines to the progress file by whichever process
  computes (main process, sector workers, frequency workers: each task is handed the file's path, `progress.set`);
  a `Tracker` that reads the lines, weighs them with the measured durations and gives (fraction, cap, rate, label,
  time left); the durations measured at the end saved for the next calculation.
- `radar/plan/optimizer.py`: events only (no change of any result): sector start / end, each frequency batch done (the
  results of `ex.map` taken one by one), plan start, each mission-level stage start / end.
- `ui/common/main_window.py`: the dialog's bar and label (dialog `ui/common/calc_progress.CalcProgress`) driven by the Tracker every second (format
  `38.2 % · Sector S01 (1/2) - coarse frequencies 37/120 · 4 min 12 s · about 6 min left`).

## 4. Tracker

| Task | What | State |
|---|---|---|
| a | This specification, decisions P1-P4 | done 6 Dec 2026 |
| b | `infra/progress.py`: events, file, Tracker (weights, rate, cap, time left), durations kept in `cache/sim/exact_durations.json` (local, excluded from git); test `tests/test_progress.py::test_progress_tracker` | **done** 6 Dec 2026 (test passed) |
| c | `radar/plan/optimizer.py`: `run(..., progress_file=)` wraps `_run` (no file: unchanged); the sectors expected (size = cells x range / 1000 km for a first estimate) and their part in the worker, frequency batches (`frequencies`, `fine frequencies`, `beam spacings`) and `plan`; each mission-level pass a part (its stage text up to the colon), the passes of the last calculation of the same mission expected; durations kept at the end; test `test_progress_events_of_the_exact_calculation` | **done** 6 Dec 2026 (test passed) |
| d | `ui/common/main_window.py`: the dialog 0-1000 driven every second (and at each sector or stage signal) by the Tracker of `<mission>.progress.txt` (unsaved mission: `app/unsaved_mission.progress.txt`; local, excluded from git), label `x % · elapsed · about y left` then the parts running with their sub-step; test `test_progress_dialog_of_rmp` | **done** 6 Dec 2026 (test passed) |
| e | Check on a real mission (TEST_MOON_RV_ATTACK, the user's run in RMP at t = 330 s, 6 Dec 2026): sectors 50-186 s (S01 109 s, S02 27 s), then 369 s without an event (assembly, couplings, mission choice), global optimisation passes 2 and 3 about 270 s each, reallocation 492 s, relief 352 s, then the relief computes the mission again. Fixes: stage `Assembly` for the gap; the passes of the relief's run apart (`Relief re-run - ...`, from the second `Assembly` after `Relief`: a relief that re-plans nothing is not a re-run, found by the test) | done: a full run of TEST_MOON_RV_ATTACK ended on 7 Dec 2026 (7287 s, its durations kept, row k) |
| f | P5 Cancel in the dialog (no re-show, "Cancelling..."; closing the window = Cancel): `ui/common/calc_progress.py` | done 7 Dec 2026 (test_progress_dialog_of_rmp passed) |
| g | P6 non-modal dialog, second calculation and close refused while running (`MainWindow.calculation_running`) | done 7 Dec 2026 (no test of the refusals yet) |
| h | P8 options shown from the start: bold line of the window, `options` line first in the progress file | done 7 Dec 2026 |
| i | P5 cancel checked in every assembly (`_assemble`), the pairs of the redundancy and of the relief (`infra/progress.check_cancel`, the calculation's cancel_cb registered by `optimizer.run`); a stop there returns `{"cancelled": True, "sectors": []}`; test `test_cancel_inside_the_mission_level_passes` | done 7 Dec 2026 (test passed) |
| j | P7 checkpoints and resume: `infra/checkpoint.py` (memoised replay: each sector's plan by its content, each assembly, the relief, the redundancies written as soon as done; numbered in the order asked; never written on a cancelled run; validity = mission + parameter fingerprint + model version + options, other validities removed); `optimizer.run(checkpoint_dir=)`, RMP: `<mission>.checkpoints/` (git-ignored), removed at the end of a calculation not cancelled; a resumed run says so in the options line and does not update the measured durations; test `test_resume_after_an_interruption` (interrupted after the first, middle and last part: same result as uninterrupted) | done 7 Dec 2026 (test passed) |
| k | P9: the durations of TEST_MOON_RV_ATTACK (7 Dec 2026, 7287 s) kept in `cache/sim/exact_durations.json`; a mission never computed expects the passes of the last calculation (`mission|last`), the saturation table only when asked; counters inside the passes: each assembly numbered in its pass, its Ku budget counted per (volume, Ku frequency) (`tracking.budget`, ~80 % of an assembly), then its other budgets; the volumes re-planned by the global passes and the allocation; phases never measured: the counter shown and the bar on the pass's expected duration; measured: on their shares; test `test_progress_counters_inside_the_passes` | coded 7 Dec 2026 (fast tests passed; to run again: test_progress_events_of_the_exact_calculation, test_cancel_inside_the_mission_level_passes, test_resume_after_an_interruption, because the Ku budget is now submitted one by one; since run in the N3s, which list them in `tests/slow_tests.json`) |
| l | The rebuild of the plan by `sim.radar_run` writes the same progress file (`<work file>.progress.txt`) and resumes from its own checkpoints (`<work file>.rebuild.checkpoints/`); the CLI prints each mission-level pass with its elapsed time | done 7 Dec 2026 (test_loop.py 6 passed). Status 14 December 2026: since 11 December 2026 `sim.radar_run` no longer rebuilds the kept calculation (it plays the mission plans, RULES LIGHT online or the real-time model, `Radar_in_the_loop_specification.md` status), so this progress file and these checkpoints are no longer written by a run |
