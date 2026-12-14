# Range ambiguity model of the play

User, 13 December 2026 (option B: model the range ambiguity, not a simple "lost beyond the listening window" gate).
Code: `radar/loop/outcome.py` (`Outcome.judge`, `_beyond`, `offer`), both engines (`radar/loop/engine.py`,
`radar/loop/fastengine.py`), `radar/loop/confirm.py` (`ConfirmManager._lost`). Tests:
`tests/test_range_ambiguity.py`. Values: `[tool.loop]` of `radar_system.toml`, proposed [D], status V since the user
decision at the end of this file.

## 1. The defect

A hostile ship of about 600 m2 (27.8 dBsm) at 1506 km was detected three times in S by the S01 search (volume
25-500 km), then tracked in Ku. Its echo returns about 10 ms after the pulse; an S01 look processes 2 x 500 km / c =
3.3 ms. The outcome judged every echo at its true range (SNR in R^-4 from the look table, eclipse only by the common
slots), with no test against the range the look processes: a far, strong body gave clean plots at its true range.

## 2. Physics kept

The radar of the play is interleaved (`search_grid.frame_interleaved` of `radar_system.toml`): the scheduler books a look's time on air only,
and every look listens over `[t, t + 2 r_l / c]` with its digital RX beams while the face transmits other looks; the
face is deaf in the common slots of its band. `r_l` is the range the look processes: its volume's range, or the
farthest range its relief listens to (`outcome.listen_ranges`, user 10 December 2026). A look's waveform comes from the
plan (`plan["wf"][bin]`: pulses `n`, PRI, TX pulse, staggered, the coherent blocks of the look table).

An echo of range `R` returns `D = 2R / c` after its pulse.

1. `R <= r_l`: the echo is judged as before, bit for bit (SNR, draws, eclipse at `t + D` by the common slots). This
   includes the range-ambiguous staggered trains of a volume that allows them: the stagger resolves their range.
2. `R > r_l`, a train of `n >= 2` pulses (multiple-time-around in the dwell): the echo of pulse `k` returns in the
   receive window of pulse `k + m`, `m = floor(D / PRI)`, at the folded delay `D_f = D - m PRI`, i.e. the folded range
   `R_f = R - m R_ua`, `R_ua = c PRI / 2`, in the same beam (main-lobe gains, the look's offsets).
   - `n - m >= ambiguity_min_pulses` (1): a plot at `R_f` when the decision passes, with the train's integration law
     over the pulses that return (windows `m .. n - 1`): per coherent block of `ppb` pulses holding `c_b` of them, the
     block's SNR x `(c_b / ppb)^2`; the total over the `n_blocks` blocks (noncentral chi-square of `2 n_blocks` degrees
     of freedom, the look's threshold: the detector integrates every block, only `c_b` hold signal). A coherent train of
     4 with 2 returning: -6 dB; a noncoherent one: -3 dB.
   - `D_f < TX pulse`: it returns while the train transmits (the per-pulse eclipse of the confirmation looks): lost.
   - `D_f > 2 r_l / c`: beyond the processed range cells of its window: lost.
   - staggered train: the stagger resolves the range, beyond the processed cells: lost.
   - the pulses of a partly folded train whose echoes return after the train are not followed ([D], MVP).
3. The echo returns after the train (`t + j PRI + D > t + (n - 1) PRI + 2 r_l / c`; for a single pulse simply
   `R > r_l`): a stray echo per pulse, energy of one pulse (`SNR_look - 10 log n`), the look's own RX gain taken back
   (its TX gain kept: that look illuminated it). It is offered to the looks of the same face and band listening when it
   returns (window `[t_B + TX pulse, t_B + 2 r_l,B / c]`), at most `stray_max_looks` (8) of them:
   - eclipsed when the band transmits at `t_rx` (the common slots, the existing rule);
   - else, per listening look B: B's RX gain toward the echo's direction (offset in the face's (u, v) from B's axis,
     in lambda / D; inside B's RX cluster, a disc of `stray_rx_cluster` (0.5) TX lattice steps, the reduction to the
     nearest RX beam as for B's own echoes; outside, the nearest RX beam of the disc's edge at `|off| - r_cl`: the
     pattern's azimuthal mean near lobes up to `tool.pattern.r_max_lam_d`, then the far sidelobe annulus means), B's
     drawn straddle losses, one pulse in one of B's coherent blocks (`1 / ppb_B`), B's samples and threshold;
   - the plot: apparent range `c (t_rx - t_B) / 2`, its direction the RX beam it came out of (the edge of B's cluster
     toward the echo, or the echo's own offset inside it), echo index -1;
   - nothing listens: lost.
4. The radar does not know a plot is folded or stray: `Detection.amb` (1 folded, 2 stray) and `Detection.src` (the
   look and echo it came from) are the truth side's diagnostics, never read by the radar, nor written in the journal.

Draws: the draws of the outcome's generator (seed, 6403) are made for every echo in the same order as before, the far
ones included; the model's own draws (fold decisions, the offers' losses and decisions) come from a generator of
their own (seed, 6408). The echoes inside the window give the same detections whatever the far echoes do.

Timeline: the two engines judge the looks in the order of their decision instants (`t + 2 r_l / c + processing`); a
stray echo returning in B's window returns after its own look's window, so its look is judged before B (both
engines). The fast engine visits a look that has no echo and no false alarm when a stray returns in its window: the
strays kept from earlier rounds are checked on arrays at the round's start, a stray created in the round marks the
looks of the round it returns in (a heap of the positions to visit). Strays are dropped once older than any look still
to judge (2 x the longest window + 0.25 s); the never-offered ones are counted eclipsed or lost then.

## 3. Choices [D]

| value | [D] | why |
|---|---|---|
| `tool.loop.range_ambiguity` | true | the model on; false restores the true-range outcome |
| `tool.loop.ambiguity_min_pulses` | 1 | the user's rule (`n - m >= 1`) |
| `tool.loop.stray_max_looks` | 8 | cost bound; about 2-3 S looks of a face listen at once on TEST_MOON_RV_ATTACK |
| `tool.loop.stray_rx_cluster` | 0.5 | the RX beams of a look cover its TX lattice cell (radius about half a step) |

Other choices: a train's spilled pulses ignored when part of it folds; B receives over its first window only (the
engines' timeline of a look, the train's later windows are not in the scheduler's timeline); the RX gain at B's scan
equal to A's (the far sidelobes dominate); the stray offered to search looks only (not to the confirmation and track
looks: their gate is a few cells); the parameters in `[tool.loop]`, not `[waveform]`, so that the cost table's
fingerprint (radar/estimate) does not change: the model acts in the play only.

## 4. Confirmations and Ku track updates

They are placed on a predicted range: the radar unfolds the range with the prediction (the gate is set where the echo
of the predicted range returns, whatever the PRI), so a tracked far object stays trackable (user: "if objects are
detected, keep them"). Their echoes are taken at their true range within the gate (`ConfirmManager._in_gate`, the
track's gate in radar/loop/track.py, unchanged), with the per-pulse eclipse of their train while it transmits (the rule
of 12 December 2026). The one change: an echo returning after the train is eclipsed when the band transmits at its real
return `t + 2R / c` (first pulse); the rule before tested `t + train + (2R / c mod PRI)`, an instant the echo does not
return at once the delay exceeds the train. Other bodies folding into a confirmation gate are not modelled ([D]).

## 5. Measured (13 December 2026, fast engine headless as the Player's engine process builds it, plan of t = 0, no
re-planning; detections compared field by field)

Identity (echoes inside the window): identical detection lists, before / after, on TEST_MOON_RV_ATTACK 0-30 s (290 detections; it
has no echo beyond its windows in 0-30 s), TEST_MOON_RV_ATTACK 0-5 s on the exact engine (52), TEST_MOON_MASS_RAID 0-30 s with
the oracle cut at 500 km (274), and TEST_MOON_MASS_RAID 540-600 s (27 696 detections, 188 tracks; no echo beyond the
windows there, the part of section 4 active: 6 170 Ku echoes, all within their train).

TEST_MOON_MASS_RAID (5 ships at 1500-2600 km; S01 25-500 km relieving S02 3000 km, so most S01 looks of the ships'
directions listen to 3000 km):

| window | echoes beyond the window | strays | offers | plots folded / stray | ship plots before -> after | confirmed before -> after | confirmed false (stray / folded) |
|---|---|---|---|---|---|---|---|
| 0-30 s | 42 | 84 | 390 | 0 / 0 | 132 -> 124 (HOST-1 3 -> 0) | 7 -> 6 | 0 |
| 0-120 s | 48 | 96 | 444 | 0 / 0 | 642 -> 635 (HOST-1 3 -> 0) | 7 -> 6 | 0 |

HOST-1 (1513 km, the ship of the defect) was seen only by S01 looks processing 500 km: its three plots and its track
are gone; the other ships' plots come from looks listening to 3000 km and stay (their small changes follow the
schedule changed by one confirmation less). The 42-48 far echoes came from 2-pulse trains (2 strays each, `m >= n`);
each stray was offered to 4-5 listening looks on average, all through far sidelobes (no plot). No folded plot: the
plans' S trains are single pulses except a 2-pulse train of PRI 3.4 ms (R_ua 515 km) in the high-scan bins.

Cost: 0-30 s, alternated runs base / new: 16.5 / 17.3 s and 15.8 / 15.1 s (92 186 looks): within the machine's noise,
about 0.17 ms of wall time per look either way.

## User decision (13 December 2026)

The four values (range_ambiguity true, ambiguity_min_pulses 1, stray_max_looks 8, stray_rx_cluster 0.5) and the choice
of offering stray echoes to search looks only are validated: status V in radar_system.toml.
