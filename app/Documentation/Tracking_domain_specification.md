# Tracking domain of interest (DI): tracks live outside the search volumes

Status: **framing** (opened 9 December 2026). Decisions of the user: `Decision_journal.md`, "Phase 6, 9 December 2026
(night): tracks live outside the search volumes, domain of interest". Steps DI-0 to DI-4 below; every variable is
asked to the user before coding.

## 1. Principle (user, 9 December 2026)

A search volume says where tracks **form**, not where they **live**. A track of interest is kept when it leaves the
volume that formed it, inside a global **domain of interest** (DI); first version: a sphere around the ship, its
radius in the radar configuration. Track parameters (update period, accuracies, priority) are common to every volume,
a function of a **threat score** of the track (to be framed by the user: supposed class from radar characterisation,
kinematics, ...; never identity). A track is dropped when it leaves the DI, plus an automatic cut-off for tracks too
costly or of very low threat. Each new track is allocated dynamically (unused resources, or by degrading the search).

**Role of the exact calculation** (user): the user defines the scenario and the radar configuration, then runs it;
the exact calculation is a **slice** at a moment T = x the player picks, its inputs the results at T = x-1 of the
real-time approximate model: the radar's own **estimate** (track file; Truth only on the oracle side), giving a
**complete verdict** (search planned again under the tracks' load, revisits held). Never a supposed population.
The operator's peak `n_targets` per volume is kept for now (sizing check of the preparation).

## 2. Inventory DI-1: where the model assumes "a track lives in its volume" (9 December 2026, read only)

Today a volume's tracking is a list of **range brackets** (`sector["tracking"]`: r_min_km, r_max_km, n_targets, rr_s,
angle_zone_deg, range_acc_m, vr_acc_mps, pd_update, p_discrimination). Its targets are the volume's class
(`optimizer.sector_target(sec)`: RCS, Swerling), spread over the faces and scan angles **like the volume's search
positions** (`share = gr["pos"] / p_all * n_targets`), in the volume's environment (jammer, clutter, sky).

| Where | What it assumes | Note |
|---|---|---|
| `core/mission.py` (header, `_SECTOR_DEFAULTS_NEED`, checks ~l.114, ~l.373) | the brackets are a key of each sector | file format of every mission (test missions, scenarios) |
| `core/tracking.py` `sector_budget` (~l.1462, AT ~l.1622-1745) | per bracket: tracks spread like the search positions, Ku update looks at the bracket's ranges, the volume's class and environment, initiation in the start bracket (`_start_bracket`), losses / re-initiation | the core of the change |
| `core/tracking.py` `budget` (~l.1955) | per volume, per face sums; Ku frequency per volume; peak view (`PEAK`) | |
| `core/tracking.py` confirmation (same function, before AT) | the confirmation of a detection in its volume | **stays per volume**: detections form there |
| `core/scheduler.py` `_classes` (~l.80-123) | initiation / track-update classes per volume and bracket, `tracks_face` | offline scheduler, timelines |
| `core/montecarlo.py` (~l.692, 765, 807, 1457) | arrivals and track states per volume / bracket | |
| `core/allocation.py` (~l.78, 119-134, 458) | track demand per volume (P3), `tracks_tenable` | priorities, shedding |
| `core/margin.py` (~l.101, 393-406) | reallocation search / tracking per volume and bracket, `tracks_face` | P7 `realloc_mode`, "degrading the search" exists here |
| `core/validation.py` (~l.153-215, 323) | verdict lines per volume and bracket (tracks held, unreachable) | the slice's complete verdict |
| `core/cost_estimate.py` (~l.236-250, 567-598), `core/cost_profile.py` (~l.445-470) | fast estimate: track split per volume like its positions, peak per bracket | |
| `core/compute.py` (~l.209-243), `core/report.py`, `core/diagnosis.py`, `core/repoint.py` | per-volume track figures (compute load, report, diagnosis) | |
| `gui/prep_tab.py` (~l.57, 1405-1464) | bracket editor inside each volume | operator interface |
| `gui/results_tab.py` (~l.131, 485, 773, 932) | track results per volume and bracket | |
| `loop/schedule.py` (~l.229), `loop/outcome.py` (~l.164) | RMPv2: the plan's track classes (E1 reserved load until R3) | R3 real tracks: they follow Truth anywhere |
| tests: `tests/test_physics.py` (~58 places), `tests/testbench.py`, `tests/impact_report.py`, every test mission | brackets per volume | large snapshot impact expected |

## 3. Steps

| Step | Content | State |
|---|---|---|
| DI-0 | close V6.53.8 (N3, refreeze, reference cases, push) | in progress |
| DI-1 | inventory above | **done** 9 Dec 2026 (draft, to complete while framing) |
| DI-2 | threat score and common track parameters | the user frames it |
| DI-3 | full framing with the user: DI (centre, radius), cut-offs (cost, threat), dynamic allocation, the slice from the live state, how each method represents it (exact slice, fast estimate, real time recalibrated), file format and migration of the missions, model version | to do |
| DI-4... | coding in small tasks, N3 at the main milestones | to do |

## 4. Open questions for DI-3 (collected)

- DI: centre (ship), radius value, one per radar configuration (parameter file) or per mission.
- Cut-off: cost measure (Ku time / energy per update?) and its threshold; threat threshold (after DI-2).
- Dynamic allocation: order between unused resources and degrading the search; which search priorities may be
  degraded (P5 then P4 as the just need, never P1?).
- The exact slice: which state of the real-time model at T = x-1 it reads (track file, search state, resources), how
  it is handed over; the preparation's plans with no target present (just need) unchanged?
- Confirmation and initiation stay in the volume that formed the detection; hand-over of a track between faces.
- What the brackets become (removed, or kept only as the peak `n_targets` sizing check, Q3).
