# Progress of the exact calculation (Radar Mission Preparation)

Requested by the user on 6 December 2026: the progress bar of the exact calculation in RMP rebuilt on the model of the
SER calculator (`SER_CALCULATOR/run_all.py` Tracker, `ser_gui.py` show_progress): a precise description of each step,
the bar moved by the completion of parts of the work.

## 1. Purpose, inputs, outputs

- **Before**: the bar counts finished sectors only (2 sectors: two jumps), then turns "busy" for the whole mission-level
  passes (global optimisation, allocation, reallocation, relief, peak, saturation, redundancy, verdict), with no weight
  and no time left.
- **Inputs**: the events of the calculation (`core.optimizer.run`): a sector starts, a batch of candidate frequencies is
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

## 3. Design (to be validated with the tracker)

- `core/progress.py` (new, no interface): the events written as short lines to the progress file by whichever process
  computes (main process, sector workers, frequency workers: the path inherited through an environment variable);
  a `Tracker` that reads the lines, weighs them with the measured durations and gives (fraction, cap, rate, label,
  time left); the durations measured at the end saved for the next calculation.
- `core/optimizer.py`: events only (no change of any result): sector start / end, each frequency batch done (the
  results of `ex.map` taken one by one), plan start, each mission-level stage start / end.
- `gui/main_window.py`: the dialog's bar and label driven by the Tracker every second (format
  `38.2 % · Sector S01 (1/2) - coarse frequencies 37/120 · 4 min 12 s · about 6 min left`).

## 4. Tracker

| Task | What | State |
|---|---|---|
| a | This specification, decisions P1-P4 | done 6 Dec 2026 |
| b | `core/progress.py`: events, file, Tracker (weights, rate, cap, time left), durations kept in `.exact_durations.json` (local, excluded from git); test `tests/test_progress.py::test_progress_tracker` | **done** 6 Dec 2026 (test passed) |
| c | `core/optimizer.py`: `run(..., progress_file=)` wraps `_run` (no file: unchanged); the sectors expected (size = cells x range / 1000 km for a first estimate) and their part in the worker, frequency batches (`frequencies`, `fine frequencies`, `beam spacings`) and `plan`; each mission-level pass a part (its stage text up to the colon), the passes of the last calculation of the same mission expected; durations kept at the end; test `test_progress_events_of_the_exact_calculation` | **done** 6 Dec 2026 (test passed) |
| d | `gui/main_window.py`: the dialog 0-1000 driven every second (and at each sector or stage signal) by the Tracker of `<mission>.progress.txt` (unsaved mission: `app/unsaved_mission.progress.txt`; local, excluded from git), label `x % · elapsed · about y left` then the parts running with their sub-step; test `test_progress_dialog_of_rmp` | **done** 6 Dec 2026 (test passed) |
| e | Check on a real mission (KKV test, the user's run in RMP at t = 330 s, 6 Dec 2026): sectors 50-186 s (S01 109 s, S02 27 s), then 369 s without an event (assembly, couplings, mission choice), global optimisation passes 2 and 3 about 270 s each, reallocation 492 s, relief 352 s, then the relief computes the mission again. Fixes: stage `Assembly` for the gap; the passes of the relief's run apart (`Relief re-run - ...`, from the second `Assembly` after `Relief`: a relief that re-plans nothing is not a re-run, found by the test) | in progress (the user's run to finish) |
