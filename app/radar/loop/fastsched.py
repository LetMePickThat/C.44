#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FAST SCHEDULER -- the online scheduler of radar/loop/schedule.py on flattened arrays, its rule compiled with numba (RMPv2
step R1 g, Documentation/radar/RMPv2_specification.md section 9, decisions N1-N7 of the user, 9 December 2026).

The SAME rule and the SAME draws as radar.loop.schedule.OnlineScheduler (built from it: its task classes, scans, sources
and initial draws), so the events are identical (test test_fast_scheduler_equals_the_online_scheduler):
  - the sources of every lane flattened (kind, priority, period, service, deadline rule, next release, frame and
    dwell counters); the Poisson sources (E1 reserved load) read block draws of their own numpy generator (the same
    values as one draw at a time);
  - a binary heap per lane keyed (priority, deadline, release, sequence) as the Python heap;
  - _advance_band transcribed: common slots, recharge pauses, harmonic Ku lanes outside the S slots, B3 alignment.
The kernel returns at a clean point (top of its loop) when a buffer must grow, be refilled or flushed; the wrapper does
it and calls again.

Looks: the geometry of every pointing of the scan order is computed once, exactly as OnlineScheduler._looks does
(direction in the ship frame, frequency, plan reference, beam width); the looks of a search event are a slice of them;
look ids in emission order, as the Python scheduler.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from numba import njit

from radar.plan import optimizer as mo
from radar.rf import radar_model as rm
from radar.plan import scheduler as sch

from . import schedule as ls

BANDS = ls.BANDS
K_CAL, K_FRAMES, K_PERIODIC, K_POISSON = 0, 1, 2, 3
GROW_HEAP, REFILL, FLUSH, GROW_SLOTS = 1, 2, 3, 4
POIS_BLOCK, POIS_MARGIN = 8192, 1024


# ----------------------------------------------------------------------------------------------- heap per lane
@njit(cache=True)
def _less(hk, l, i, j):
    for c in range(5):
        a, b = hk[l, i, c], hk[l, j, c]
        if a < b:
            return True
        if a > b:
            return False
    return False


@njit(cache=True)
def _swap(hk, hi, hd, l, i, j):
    for c in range(5):
        x = hk[l, i, c]
        hk[l, i, c] = hk[l, j, c]
        hk[l, j, c] = x
    for c in range(2):
        y = hi[l, i, c]
        hi[l, i, c] = hi[l, j, c]
        hi[l, j, c] = y
    z = hd[l, i]
    hd[l, i] = hd[l, j]
    hd[l, j] = z


@njit(cache=True)
def _push(hk, hi, hd, hn, l, p0, p1, dl, rel, seq, src, dwell, dur):
    i = hn[l]
    hk[l, i, 0] = p0
    hk[l, i, 1] = p1
    hk[l, i, 2] = dl
    hk[l, i, 3] = rel
    hk[l, i, 4] = seq
    hi[l, i, 0] = src
    hi[l, i, 1] = dwell
    hd[l, i] = dur
    hn[l] = i + 1
    while i > 0:
        p = (i - 1) // 2
        if _less(hk, l, i, p):
            _swap(hk, hi, hd, l, i, p)
            i = p
        else:
            break


@njit(cache=True)
def _pop(hk, hi, hd, hn, l, out_k, out_i):
    """The heap top of lane l into out_k (5) / out_i (2); returns its duration."""
    for c in range(5):
        out_k[c] = hk[l, 0, c]
    out_i[0] = hi[l, 0, 0]
    out_i[1] = hi[l, 0, 1]
    dur = hd[l, 0]
    n = hn[l] - 1
    hn[l] = n
    if n > 0:
        for c in range(5):
            hk[l, 0, c] = hk[l, n, c]
        hi[l, 0, 0] = hi[l, n, 0]
        hi[l, 0, 1] = hi[l, n, 1]
        hd[l, 0] = hd[l, n]
        i = 0
        while True:
            a, b, m = 2 * i + 1, 2 * i + 2, i
            if a < n and _less(hk, l, a, m):
                m = a
            if b < n and _less(hk, l, b, m):
                m = b
            if m == i:
                break
            _swap(hk, hi, hd, l, i, m)
            i = m
    return dur


# ----------------------------------------------------------------------------------------------- sources
@njit(cache=True)
def _frame_step(s, src_f, src_i, src_frame, f_nd):
    """period / dwells of the source's current frame (_Source._step)."""
    f = src_i[s, 2] + src_frame[s] % src_i[s, 3]
    nd = f_nd[f]
    return src_f[s, 2] / max(1, nd)


@njit(cache=True)
def _src_pop(s, src_f, src_i, src_next, src_frame, src_idx, src_ppos, f_d0, f_nd, d_dur, pbuf, rec):
    """The next release of source s into rec = (release, deadline, duration, dwell); prepares the one after it."""
    kind = src_i[s, 1]
    t = src_next[s]
    period = src_f[s, 2]
    if kind == K_CAL:
        rec[0], rec[1], rec[2], rec[3] = t, t + src_f[s, 5], src_f[s, 3], -1.0
        src_next[s] = t + period
    elif kind == K_FRAMES:
        f = src_i[s, 2] + src_frame[s] % src_i[s, 3]
        d = f_d0[f] + src_idx[s]
        rec[0], rec[1], rec[2], rec[3] = t, t + period, d_dur[d], float(d)
        step = period / max(1, f_nd[f])
        src_idx[s] += 1
        if src_idx[s] >= f_nd[f]:
            src_idx[s] = 0
            src_frame[s] += 1
        src_next[s] = t + step
    elif kind == K_PERIODIC:
        rec[0], rec[1], rec[2], rec[3] = t, t + src_f[s, 5], src_f[s, 3], -1.0
        src_next[s] = t + period / src_f[s, 4]
    else:
        rec[0], rec[1], rec[2], rec[3] = t, t + 1e9, src_f[s, 3], -1.0
        row = src_i[s, 4]
        src_next[s] = t + pbuf[row, src_ppos[s]]
        src_ppos[s] += 1


@njit(cache=True)
def _bound(l, t_end, lane_s0, lane_s1, src_i, src_next, src_step, src_ppos, pbuf):
    """An upper bound of the releases of lane l up to t_end (-1: the Poisson draws must be refilled first)."""
    n = 0
    for s in range(lane_s0[l], lane_s1[l]):
        tn = src_next[s]
        if not tn <= t_end:
            continue
        if src_i[s, 1] == K_POISSON:
            row, p = src_i[s, 4], src_ppos[s]
            n += 1
            while True:
                if p >= pbuf.shape[1]:
                    return -1
                tn += pbuf[row, p]
                p += 1
                if tn > t_end:
                    break
                n += 1
        elif src_step[s] > 0.0:
            n += int((t_end - tn) / src_step[s]) + 2
        else:
            n += 1
    return n


@njit(cache=True)
def _release_until(l, t, lane_s0, lane_s1, nr, seq, src_f, src_i, src_next, src_frame, src_idx, src_ppos,
                   f_d0, f_nd, d_dur, pbuf, hk, hi, hd, hn, rec):
    if t < nr[l]:
        return
    for s in range(lane_s0[l], lane_s1[l]):
        while src_next[s] <= t:
            _src_pop(s, src_f, src_i, src_next, src_frame, src_idx, src_ppos, f_d0, f_nd, d_dur, pbuf, rec)
            _push(hk, hi, hd, hn, l, src_f[s, 0], src_f[s, 1], rec[1], rec[0], float(seq[l]), s, int(rec[3]), rec[2])
            seq[l] += 1
    m = np.inf
    for s in range(lane_s0[l], lane_s1[l]):
        if src_next[s] < m:
            m = src_next[s]
    nr[l] = m


@njit(cache=True)
def _pull(l, t, lane_s0, lane_s1, nr, seq, src_f, src_i, src_next, src_frame, src_idx, src_ppos, f_d0, f_nd,
          d_dur, pbuf, hk, hi, hd, hn, rec):
    """_Lane.pull: the next search dwell due within its dwell step brought forward to t (B3)."""
    best = -1
    for s in range(lane_s0[l], lane_s1[l]):
        if src_i[s, 1] == K_FRAMES and src_next[s] - t <= _frame_step(s, src_f, src_i, src_frame, f_nd):
            if best < 0 or src_next[s] < src_next[best]:
                best = s
    if best < 0:
        return False
    _src_pop(best, src_f, src_i, src_next, src_frame, src_idx, src_ppos, f_d0, f_nd, d_dur, pbuf, rec)
    _push(hk, hi, hd, hn, l, src_f[best, 0], src_f[best, 1], rec[1], rec[0], float(seq[l]), best, int(rec[3]),
          rec[2])
    seq[l] += 1
    m = np.inf
    for s in range(lane_s0[l], lane_s1[l]):
        if src_next[s] < m:
            m = src_next[s]
    nr[l] = m
    return True


@njit(cache=True)
def _blocked(t, dur, sl, n_s):
    """Ku task on a harmonic face: the end of the S slot it would overlap, else -1 (-> None)."""
    lo, hi_ = 0, n_s                                 # first slot whose start > t (bisect_right on (t, inf))
    while lo < hi_:
        mid = (lo + hi_) // 2
        if sl[0, mid, 0] <= t:
            lo = mid + 1
        else:
            hi_ = mid
    k = lo
    if k > 0 and sl[0, k - 1, 1] > t:
        k -= 1
    if k < n_s and sl[0, k, 0] < t + dur and sl[0, k, 1] > t:
        return sl[0, k, 1]
    return -1.0


@njit(cache=True)
def _head(l, has_after, ad, hn, hd):
    """Duration of the lane's head (the task after its pause, else its heap top), -1 when none."""
    if has_after[l]:
        return ad[l]
    if hn[l] > 0:
        return hd[l, 0]
    return -1.0


@njit(cache=True)
def _take(l, has_after, ak, ai, ad, hk, hi, hd, hn, out_k, out_i):
    if has_after[l]:
        has_after[l] = False
        for c in range(5):
            out_k[c] = ak[l, c]
        out_i[0], out_i[1] = ai[l, 0], ai[l, 1]
        return ad[l]
    return _pop(hk, hi, hd, hn, l, out_k, out_i)


# ----------------------------------------------------------------------------------------------- one band
@njit(cache=True)
def advance_band(b, t_until, align, band_l, band_t,
                 lane_s0, lane_s1, lane_harm, lane_lim, lane_ratio, busy, free, nr, seq,
                 has_after, ak, ai, ad, hk, hi, hd, hn,
                 src_f, src_i, src_next, src_frame, src_idx, src_ppos, f_d0, f_nd, d_dur, pbuf,
                 sl, n_sl, ev_f, ev_i, n_ev, pz_f, pz_i, n_pz, src_step, dur_max, need):
    """OnlineScheduler._advance_band on arrays. Returns 0 when band b reached t_until, else a buffer code (the band's
    time kept in band_t[b], the state left at the top of the loop)."""
    l0, l1 = band_l[b, 0], band_l[b, 1]
    harm = False
    for l in range(l0, l1):
        if lane_harm[l]:
            harm = True
    rec = np.empty(4)
    tk = np.empty(5)
    ti = np.empty(2, np.int64)
    starts = np.empty(l1 - l0 + 1, np.int64)
    in_starts = np.zeros(l1 - l0 + 1, np.bool_)
    cap_h = hk.shape[1]
    t = band_t[b]
    while True:
        # ---- buffers at a clean point
        # (the ready tasks plus every release possible before the end of the next slot, the pulled dwell: no
        #  buffer can overflow inside the step; numba does not check the bounds)
        for s in range(src_i.shape[0]):
            if src_i[s, 1] == K_POISSON and src_i[s, 4] >= 0 and src_ppos[s] > pbuf.shape[1] - POIS_MARGIN:
                band_t[b] = t
                return REFILL
        tot = 0
        h_need = 0
        for l in range(l0, l1):
            bnd = _bound(l, t + dur_max, lane_s0, lane_s1, src_i, src_next, src_step, src_ppos, pbuf)
            if bnd < 0:
                band_t[b] = t
                return REFILL
            q = hn[l] + bnd + 2
            tot += q
            if q > h_need:
                h_need = q
        if h_need > cap_h:
            need[0] = h_need
            band_t[b] = t
            return GROW_HEAP
        if n_ev[0] + tot + 1 > ev_f.shape[0] or n_pz[0] + (l1 - l0) + 1 > pz_f.shape[0]:
            need[1] = tot + 1
            band_t[b] = t
            return FLUSH
        if n_sl[b] + 1 >= sl.shape[1]:
            band_t[b] = t
            return GROW_SLOTS
        # ---- the lanes that transmit in this slot
        n_st = 0
        for l in range(l0, l1):
            in_starts[l - l0] = False
            if t >= nr[l]:
                _release_until(l, t, lane_s0, lane_s1, nr, seq, src_f, src_i, src_next, src_frame, src_idx,
                               src_ppos, f_d0, f_nd, d_dur, pbuf, hk, hi, hd, hn, rec)
            hdur = _head(l, has_after, ad, hn, hd)
            if hdur < 0.0:
                busy[l] = 0.0
                continue
            if free[l] > t:
                continue
            if busy[l] > 0 and busy[l] + hdur > lane_lim[l]:
                pause = busy[l] * lane_ratio[l]
                d = _take(l, has_after, ak, ai, ad, hk, hi, hd, hn, tk, ti)
                for c in range(5):
                    ak[l, c] = tk[c]
                ai[l, 0], ai[l, 1] = ti[0], ti[1]
                ad[l] = d
                has_after[l] = True
                j = n_pz[0]
                pz_f[j, 0], pz_f[j, 1] = t, pause
                pz_i[j] = l
                n_pz[0] = j + 1
                free[l] = t + pause
                busy[l] = 0.0
                continue
            if harm and lane_harm[l] and _blocked(t, hdur, sl, n_sl[0]) >= 0.0:
                continue
            starts[n_st] = l
            in_starts[l - l0] = True
            n_st += 1
        if n_st == 0:
            nxt = np.inf
            for l in range(l0, l1):
                if nr[l] < nxt:
                    nxt = nr[l]
                if free[l] > t and free[l] < nxt:
                    nxt = free[l]
                if lane_harm[l] and (has_after[l] or hn[l] > 0):
                    bl = _blocked(t, _head(l, has_after, ad, hn, hd), sl, n_sl[0])
                    if bl >= 0.0 and bl < nxt:
                        nxt = bl
            if not math.isfinite(nxt) or nxt >= t_until:
                if math.isfinite(nxt):
                    band_t[b] = max(t, min(nxt, t_until))
                else:
                    band_t[b] = t_until
                return 0
            t = nxt
            continue
        if t >= t_until:
            band_t[b] = t
            return 0
        if align:                                    # B3: the idle faces join the common slot with their next dwell
            for l in range(l0, l1):
                if (not in_starts[l - l0] and free[l] <= t and not has_after[l] and hn[l] == 0
                        and not (lane_harm[l] and b == 1)
                        and _pull(l, t, lane_s0, lane_s1, nr, seq, src_f, src_i, src_next, src_frame, src_idx,
                                  src_ppos, f_d0, f_nd, d_dur, pbuf, hk, hi, hd, hn, rec)):
                    hdur = hd[l, 0]
                    if not (busy[l] > 0 and busy[l] + hdur > lane_lim[l]):
                        starts[n_st] = l
                        in_starts[l - l0] = True
                        n_st += 1
        length = 0.0
        for q in range(n_st):
            h = _head(starts[q], has_after, ad, hn, hd)
            if h > length:
                length = h
        for q in range(n_st):
            l = starts[q]
            used = 0.0
            lim = lane_lim[l]
            while True:
                d = _take(l, has_after, ak, ai, ad, hk, hi, hd, hn, tk, ti)
                ts = t + used
                j = n_ev[0]
                ev_f[j, 0], ev_f[j, 1], ev_f[j, 2] = ts, d, tk[3]
                ev_i[j, 0], ev_i[j, 1], ev_i[j, 2] = l, ti[0], ti[1]
                n_ev[0] = j + 1
                used += d
                busy[l] += d
                if t + used >= nr[l]:
                    _release_until(l, t + used, lane_s0, lane_s1, nr, seq, src_f, src_i, src_next, src_frame,
                                   src_idx, src_ppos, f_d0, f_nd, d_dur, pbuf, hk, hi, hd, hn, rec)
                nd = _head(l, has_after, ad, hn, hd)
                if (nd < 0.0 or used + nd > length + 1e-15 or busy[l] + nd > lim
                        or (lane_harm[l] and _blocked(t + used, nd, sl, n_sl[0]) >= 0.0)):
                    break
        k = n_sl[b]
        sl[b, k, 0], sl[b, k, 1] = t, t + length
        n_sl[b] = k + 1
        t += length


# ----------------------------------------------------------------------------------------------- the wrapper
def _ranges(starts, counts) -> np.ndarray:
    """The concatenated ranges [starts[i], starts[i] + counts[i]) in order (an empty range for a count <= 0)."""
    starts = np.asarray(starts, np.int64).reshape(-1)
    counts = np.maximum(np.asarray(counts, np.int64).reshape(-1), 0)
    tot = int(counts.sum())
    if tot == 0:
        return np.zeros(0, np.int64)
    off = np.arange(tot, dtype=np.int64) - np.repeat(np.cumsum(counts) - counts, counts)
    return np.repeat(starts, counts) + off


class FastScheduler:
    """radar.loop.schedule.OnlineScheduler on arrays: advance(t_until) -> the events started before t_until (and those filling
    the last slots), sorted as the Python scheduler: a dict of arrays (t_s, duration_s, face, band 0 S / 1 Ku, src,
    release_s, look_start, look_count); looks(...) the look arrays; slots(band) (n, 2)."""

    def __init__(self, mission: dict, res: dict, seed: int = 1, scans: Optional[dict] = None,
                 faces: Sequence[int] = (0, 1, 2, 3), cal_phase: Optional[Tuple[float, float]] = None,
                 heap_cap: int = 4096, ev_cap: int = 1 << 16, sl_cap: int = 1 << 16,
                 base: Optional["ls.OnlineScheduler"] = None):
        """base: an OnlineScheduler not advanced yet to flatten (the tests); None: built here."""
        if base is None:
            base = ls.OnlineScheduler(mission, res, seed=seed, scans=scans, faces=faces, cal_phase=cal_phase)
        self.base = base
        self.scans, self.plans, self.align = base.scans, base.plans, base.align
        lanes = [(bi, ln) for bi, b in enumerate(BANDS) for ln in base.lanes[b]]   # (gap E: every lane, injected tasks)
        self.n_lanes = L = len(lanes)
        self.lane_face = np.array([ln.face for _bi, ln in lanes], np.int64)
        self.lane_band = np.array([bi for bi, _ln in lanes], np.int64)
        self.band_l = np.zeros((2, 2), np.int64)
        for bi in range(2):
            idx = [i for i, (b_, _ln) in enumerate(lanes) if b_ == bi]
            self.band_l[bi] = (idx[0], idx[-1] + 1) if idx else (0, 0)
        self.lane_harm = np.array([bool(ln.harmonic) for _b, ln in lanes], np.bool_)
        self.lane_lim = np.array([ln.lim for _b, ln in lanes], float)
        self.lane_ratio = np.array([ln.ratio for _b, ln in lanes], float)
        self.busy = np.zeros(L)
        self.free = np.zeros(L)
        self.nr = np.array([ln.nr for _b, ln in lanes], float)
        self.seq = np.zeros(L, np.int64)
        self.has_after = np.zeros(L, np.bool_)
        self.ak, self.ai, self.ad = np.zeros((L, 5)), np.zeros((L, 2), np.int64), np.zeros(L)
        self.hk = np.zeros((L, heap_cap, 5))
        self.hi = np.zeros((L, heap_cap, 2), np.int64)
        self.hd = np.zeros((L, heap_cap))
        self.hn = np.zeros(L, np.int64)
        # ---- sources
        src_f, src_i, nxt, self.src_kind, self.src_label, self.src_prio, self.src_sector = [], [], [], [], [], [], []
        f_d0, f_nd, d_dur, d_p0, d_np, pts = [], [], [], [], [], []
        self._pgen: List[Tuple[np.random.Generator, float]] = []
        lane_s0, lane_s1 = [], []
        for l, (bi, ln) in enumerate(lanes):
            lane_s0.append(len(src_f))
            for s in ln.sources:
                c = s.c
                kind, frame0, nfr, prow, dl_off = K_PERIODIC, 0, 1, -1, 0.0
                active = math.isfinite(s.next_t)
                if c.kind == "cal":
                    kind, dl_off = K_CAL, c.period * sch.CAL_MAX_DELAY_FRAC
                elif c.kind == "search" and s.frames:
                    kind, frame0, nfr = K_FRAMES, len(f_nd), len(s.frames)
                    for dw, uv in s.frames:
                        f_d0.append(len(d_dur))
                        f_nd.append(len(dw))
                        for jd, dwt in enumerate(dw):
                            d_dur.append(float(dwt))
                            grp = uv[jd] if uv else ()
                            d_p0.append(len(pts))
                            d_np.append(len(grp))
                            pts.extend(grp)
                elif c.kind in ("search", "update"):
                    kind = K_PERIODIC
                    dl_off = c.period if c.kind == "search" else sch.UPDATE_JITTER_FRAC * c.period
                else:
                    kind = K_POISSON
                    if active:
                        prow = len(self._pgen)
                        self._pgen.append((s.rng, 1.0 / c.rate))
                src_f.append((float(c.prio[0]), float(c.prio[1]), float(c.period or 0.0), float(c.s),
                              float(c.count or 0.0), float(dl_off)))
                src_i.append((l, kind, frame0, nfr, prow, 0))
                nxt.append(float(s.next_t))
                self.src_kind.append(c.kind)
                self.src_label.append(c.label)
                self.src_prio.append(c.prio)
                self.src_sector.append(c.sector)
            lane_s1.append(len(src_f))
        self.lane_s0, self.lane_s1 = np.array(lane_s0, np.int64), np.array(lane_s1, np.int64)
        self.src_f = np.array(src_f, float).reshape(-1, 6)
        self.src_i = np.array(src_i, np.int64).reshape(-1, 6)
        self.src_next = np.array(nxt, float)
        n_s = len(src_f)
        self.src_frame = np.zeros(n_s, np.int64)
        self.src_idx = np.zeros(n_s, np.int64)
        self.src_ppos = np.zeros(n_s, np.int64)
        self.f_d0, self.f_nd = np.array(f_d0 or [0], np.int64), np.array(f_nd or [1], np.int64)
        self.d_dur = np.array(d_dur or [0.0], float)
        self.d_p0, self.d_np = np.array(d_p0 or [0], np.int64), np.array(d_np or [0], np.int64)
        self.src_step = self._steps()
        self.dur_max = float(max(self.d_dur.max(initial=0.0), self.src_f[:, 3].max(initial=0.0)))
        self.need = np.zeros(2, np.int64)
        # ---- the faces' heat and shedding (V6.56.1, as OnlineScheduler: the same grid, the same levels)
        self.thermal = ls.FaceThermal(res)
        th, g_of = self.thermal, ls.reuse_g(res)
        self.src_base_period = self.src_f[:, 2].copy()
        self.src_search = np.array([k_ == "search" for k_ in self.src_kind], np.bool_)
        self.src_p4 = np.array([int(p_[0]) == 4 for p_ in self.src_prio], np.bool_)
        self.src_g = np.array([g_of.get(str(sc), 1.0) for sc in self.src_sector], float)
        self.src_face = self.lane_face[self.src_i[:, 0]] if n_s else np.zeros(0, np.int64)
        self.src_held = np.zeros(n_s, np.bool_)
        self.src_rate = np.array([th.rate_w(BANDS[int(self.lane_band[self.src_i[si, 0]])], self.src_kind[si],
                                            self.src_sector[si]) for si in range(n_s)], float)
        self.inj_rate = np.array([th.rate_w(b, "confirm", None) for b in BANDS], float)
        self.pbuf = np.zeros((max(1, len(self._pgen)), POIS_BLOCK))
        self._jobs: Dict[int, Tuple[str, Tuple[int, int]]] = {}    # gap E: injected task -> (label, priority)
        for row, (g, scale) in enumerate(self._pgen):
            self.pbuf[row] = g.exponential(scale, size=POIS_BLOCK)
        # ---- buffers
        self.band_t = np.zeros(2)
        self.sl = np.zeros((2, sl_cap, 2))
        self.n_sl = np.zeros(2, np.int64)
        self.ev_f, self.ev_i, self.n_ev = np.zeros((ev_cap, 3)), np.zeros((ev_cap, 3), np.int64), np.zeros(1, np.int64)
        self.pz_f, self.pz_i, self.n_pz = np.zeros((4096, 2)), np.zeros(4096, np.int64), np.zeros(1, np.int64)
        self._pauses: List[Tuple[int, float, float]] = []
        # (endless play, 17 December 2026) the Player bounds what only the tests and the headless journal read: the
        # recharge pauses not recorded, the executed injected tasks' labels forgotten (forget_jobs), the slots no
        # query can reach any more dropped (prune_slots); none of them feeds the scheduling (the same events)
        self.record_pauses = True
        self.bounded = False
        self.generation = 0                          # bumped by adopt (its sources renumbered: LiveLoad's costs)
        # ---- the geometry of every pointing (as OnlineScheduler._looks, computed once)
        self._pointings(pts)
        self.look_id = 0

    def _steps(self) -> np.ndarray:
        """The shortest interval between two releases of each source (the buffers' bound)."""
        n_s = len(self.src_f)
        step = np.zeros(n_s)
        for si in range(n_s):
            k_, per = int(self.src_i[si, 1]), float(self.src_f[si, 2])
            if k_ == K_CAL:
                step[si] = per
            elif k_ == K_FRAMES:
                f0, nf = int(self.src_i[si, 2]), int(self.src_i[si, 3])
                step[si] = per / max(1, int(self.f_nd[f0:f0 + nf].max()))
            elif k_ == K_PERIODIC and self.src_f[si, 4] > 0:
                step[si] = per / float(self.src_f[si, 4])
        return step

    # ------------------------------------------------------------------------------------------- pointings
    def _pointings(self, pts: list) -> None:
        n = len(pts)
        self.p_uv = np.array(pts, float).reshape(-1, 2)
        self.p_dir = np.zeros((n, 3))
        self.p_dir_t: List[tuple] = [()] * n
        self.p_freq = np.zeros(n)
        self.p_hpbw = np.zeros(n)
        self.p_sector = np.full(n, -1, np.int64)
        self.p_bin = np.zeros(n, np.int64)
        self.p_ref: List[str] = [""] * n
        self.p_face = np.full(n, -1, np.int64)             # (RT-5) the face of the source each pointing belongs to
        self.p_src = np.full(n, -1, np.int64)              # (RT-5) that source
        self.sector_ids: List[str] = []
        sid_ix: Dict[str, int] = {}
        frames = [tuple(np.array(v, float) for v in mo.face_frame(p)) for p in mo.FACE_PHI]
        # (the pointing -> its source's face and sector: walk the frames table)
        owner = np.full(n, -1, np.int64)
        for s in range(len(self.src_i)):
            if self.src_i[s, 1] != K_FRAMES:
                continue
            f0, nf = self.src_i[s, 2], self.src_i[s, 3]
            for f in range(f0, f0 + nf):
                for d in range(self.f_d0[f], self.f_d0[f] + self.f_nd[f]):
                    owner[self.d_p0[d]:self.d_p0[d] + self.d_np[d]] = s
        cache: Dict[tuple, tuple] = {}
        for i in range(n):
            s = int(owner[i])
            if s < 0:
                continue
            self.p_face[i], self.p_src[i] = int(self.lane_face[self.src_i[s, 0]]), s
            sec = self.src_sector[s]
            if sec not in self.plans:
                continue
            face = int(self.lane_face[self.src_i[s, 0]])
            u, v = (float(x) for x in pts[i])
            key = (sec, face, u, v)
            g = cache.get(key)
            if g is None:
                p = self.plans[sec]
                f = float(p["freq_ghz"])
                pat = rm._pattern(f)
                hp0 = math.degrees(pat.tx.hpbw * rm.lambda_m(f) / rm.ARRAY_ENVELOPE_M)
                nn, eu, ev = frames[face]
                w = math.sqrt(max(0.0, 1.0 - u * u - v * v))
                d = u * eu + v * ev + w * nn
                d = d / np.linalg.norm(d)
                theta = math.degrees(math.asin(min(1.0, math.hypot(u, v))))
                ib = min(int(theta // mo.THETA_BIN_DEG), len(p["wf"]) - 1)
                while ib > 0 and p["wf"][ib] is None:
                    ib -= 1
                g = ((float(d[0]), float(d[1]), float(d[2])), f, ls.plan_ref(sec, ib), hp0 / max(w, 1e-3), ib)
                cache[key] = g
            if sec not in sid_ix:
                sid_ix[sec] = len(self.sector_ids)
                self.sector_ids.append(sec)
            self.p_dir_t[i] = g[0]
            self.p_dir[i] = g[0]
            self.p_freq[i], self.p_ref[i], self.p_hpbw[i], self.p_bin[i] = g[1], g[2], g[3], g[4]
            self.p_sector[i] = sid_ix[sec]

    # ------------------------------------------------------------------------------------------- buffers
    def _handle(self, code: int) -> None:
        if code == GROW_HEAP:
            cap = max(self.hk.shape[1] * 2, int(self.need[0]))
            for name in ("hk", "hi", "hd"):
                a = getattr(self, name)
                b = np.zeros((a.shape[0], cap) + a.shape[2:], a.dtype)
                b[:, :a.shape[1]] = a
                setattr(self, name, b)
        elif code == REFILL:
            for s in range(len(self.src_i)):
                row = self.src_i[s, 4]
                if self.src_i[s, 1] != K_POISSON or row < 0:
                    continue
                pos = int(self.src_ppos[s])
                g, scale = self._pgen[row]
                left = self.pbuf[row, pos:].copy()
                self.pbuf[row, :len(left)] = left
                self.pbuf[row, len(left):] = g.exponential(scale, size=POIS_BLOCK - len(left))
                self.src_ppos[s] = 0
        elif code == FLUSH:
            self._flush()
            need = int(self.need[1])                 # the ready tasks alone may exceed the buffer: grow it
            if need > self.ev_f.shape[0]:
                cap = max(need, 2 * self.ev_f.shape[0])
                self.ev_f = np.zeros((cap,) + self.ev_f.shape[1:], self.ev_f.dtype)
                self.ev_i = np.zeros((cap,) + self.ev_i.shape[1:], self.ev_i.dtype)
            need = self.n_lanes + 1
            if need >= self.pz_f.shape[0]:
                cap = 2 * need
                self.pz_f = np.zeros((cap,) + self.pz_f.shape[1:], self.pz_f.dtype)
                self.pz_i = np.zeros((cap,) + self.pz_i.shape[1:], self.pz_i.dtype)
        elif code == GROW_SLOTS:
            b = np.zeros((2, self.sl.shape[1] * 2, 2))
            b[:, :self.sl.shape[1]] = self.sl
            self.sl = b

    def _flush(self) -> None:
        n = int(self.n_ev[0])
        self._chunks.append((self.ev_f[:n].copy(), self.ev_i[:n].copy()))
        self.n_ev[0] = 0
        m = int(self.n_pz[0])
        if self.record_pauses:                       # (only pauses() reads them: tests; the Player does not record)
            for j in range(m):
                self._pauses.append((int(self.pz_i[j]), float(self.pz_f[j, 0]), float(self.pz_f[j, 1])))
        self.n_pz[0] = 0

    # ------------------------------------------------------------------------------------------- gap E
    def inject(self, face: int, band: str, release: float, prio: Tuple[int, int], deadline: float, duration: float,
               label: str, job: int) -> None:
        """radar.loop.schedule.OnlineScheduler.inject on the arrays (the dwell field carries -2 - job)."""
        bi = BANDS.index(band)
        l = next(i for i in range(self.n_lanes) if self.lane_band[i] == bi and self.lane_face[i] == int(face))
        if self.hn[l] + 1 >= self.hk.shape[1]:
            self.need[0] = self.hk.shape[1] + 1
            self._handle(GROW_HEAP)
        _push(self.hk, self.hi, self.hd, self.hn, l, float(prio[0]), float(prio[1]), float(deadline), float(release),
              float(self.seq[l]), -1, -2 - int(job), float(duration))
        self.seq[l] += 1
        self._jobs[int(job)] = (label, tuple(prio))
        if float(duration) > self.dur_max:
            self.dur_max = float(duration)

    _STATE = ("busy", "free", "nr", "seq", "has_after", "ak", "ai", "ad", "hn", "src_next", "src_frame", "src_idx",
              "src_ppos", "pbuf", "band_t", "n_sl", "src_f", "src_held")

    def snapshot(self) -> dict:
        """The state the scheduling changes (gap E: the fast engine schedules ahead and comes back to a cycle)."""
        m = int(self.hn.max(initial=0))
        snap = {k: getattr(self, k).copy() for k in self._STATE}
        snap.update(hk=self.hk[:, :m].copy(), hi=self.hi[:, :m].copy(), hd=self.hd[:, :m].copy(), look_id=self.look_id,
                    n_pauses=len(self._pauses), dur_max=self.dur_max,
                    gens=[g.bit_generator.state for g, _s in self._pgen], thermal=self.thermal.snapshot())
        return snap

    def restore(self, snap: dict) -> None:
        for k in self._STATE:
            a = getattr(self, k)
            if a.shape == snap[k].shape:
                a[...] = snap[k]
            else:
                setattr(self, k, snap[k].copy())
        m = snap["hk"].shape[1]
        self.hk[:, :m], self.hi[:, :m], self.hd[:, :m] = snap["hk"], snap["hi"], snap["hd"]
        self.look_id, self.dur_max = snap["look_id"], snap["dur_max"]
        del self._pauses[snap["n_pauses"]:]
        for (g, _s), st in zip(self._pgen, snap["gens"]):
            g.bit_generator.state = st
        self.thermal.restore(snap["thermal"])

    def _advance_band(self, bi: int, t_until: float) -> None:
        if self.band_l[bi, 1] <= self.band_l[bi, 0]:
            self.band_t[bi] = max(self.band_t[bi], t_until)
            return
        while True:
            code = advance_band(bi, float(t_until), self.align, self.band_l, self.band_t,
                                self.lane_s0, self.lane_s1, self.lane_harm, self.lane_lim, self.lane_ratio,
                                self.busy, self.free, self.nr, self.seq,
                                self.has_after, self.ak, self.ai, self.ad, self.hk, self.hi, self.hd, self.hn,
                                self.src_f, self.src_i, self.src_next, self.src_frame, self.src_idx, self.src_ppos,
                                self.f_d0, self.f_nd, self.d_dur, self.pbuf,
                                self.sl, self.n_sl, self.ev_f, self.ev_i, self.n_ev, self.pz_f, self.pz_i, self.n_pz,
                                self.src_step, self.dur_max, self.need)
            if code == 0:
                return
            self._handle(code)

    def advance(self, t_until: float) -> Dict[str, np.ndarray]:
        """Every task started before t_until (S first, as the Python scheduler), sorted by (t, band, face)."""
        self._chunks: List[Tuple[np.ndarray, np.ndarray]] = []
        th = self.thermal
        t_until = float(t_until)
        while True:                                  # V6.56.1: the heat followed at each grid instant passed
            g = th.next_grid()
            last = g > t_until
            n0 = len(self._chunks)
            for bi in range(2):
                self._advance_band(bi, t_until if last else g)
            self._flush()
            part = self._chunks[n0:]
            if part:
                pf = np.concatenate([c[0] for c in part])
                pi = np.concatenate([c[1] for c in part])
                if len(pf):
                    lane, src = pi[:, 0], pi[:, 1]
                    bnd = self.lane_band[lane]
                    rate = np.where(src >= 0, self.src_rate[np.maximum(src, 0)] if len(self.src_rate)
                                    else 0.0, self.inj_rate[bnd])
                    th.add(pf[:, 0], bnd, self.lane_face[lane], pf[:, 1] * rate)
            if last:
                break
            if th.update():
                self._shed(g)
        ef = np.concatenate([c[0] for c in self._chunks]) if self._chunks else np.zeros((0, 3))
        ei = np.concatenate([c[1] for c in self._chunks]) if self._chunks else np.zeros((0, 3), np.int64)
        src, dwell = ei[:, 1], ei[:, 2]
        nlk = np.where(dwell >= 0, self.d_np[np.maximum(dwell, 0)], 0)
        p0 = np.where(dwell >= 0, self.d_p0[np.maximum(dwell, 0)], 0)
        if len(nlk):                                 # (a pointing of a sector without a plan: no look)
            ok_sec = self.p_sector[np.minimum(p0, max(len(self.p_sector) - 1, 0))] >= 0 if len(self.p_sector) \
                else np.zeros(len(nlk), bool)
            nlk = np.where(ok_sec, nlk, 0)
        lid0 = self.look_id + np.concatenate([[0], np.cumsum(nlk)[:-1]]).astype(np.int64) if len(nlk) else \
            np.zeros(0, np.int64)
        self.look_id += int(nlk.sum())
        lane = ei[:, 0]
        face, band = self.lane_face[lane], self.lane_band[lane]
        # Python: out.sort(key=(t_s, band, face)), the band compared as a string ("Ku" < "S"), a stable sort
        band_key = np.where(band == 1, 0, 1)
        o = np.argsort(face, kind="stable")
        o = o[np.argsort(band_key[o], kind="stable")]
        o = o[np.argsort(ef[o, 0], kind="stable")]
        job = np.where(dwell <= -2, -2 - dwell, -1)
        return {"t_s": ef[o, 0], "duration_s": ef[o, 1], "release_s": ef[o, 2], "face": face[o], "band": band[o],
                "src": src[o], "p0": p0[o], "n_looks": nlk[o], "look_id0": lid0[o], "job": job[o]}

    def _shed(self, t: float) -> None:
        """OnlineScheduler._shed on the arrays."""
        if not len(self.src_f):
            return
        lv = self.thermal.level[self.src_face]
        sr = self.src_search
        self.src_f[:, 2] = np.where(sr & (lv >= 1), self.src_base_period * self.src_g, self.src_base_period)
        held = sr & self.src_p4 & (lv >= 2)
        hold = held & ~self.src_held & np.isfinite(self.src_next)      # (an idle source stays idle)
        rel = ~held & self.src_held
        self.src_next[hold] = np.inf
        self.src_next[rel] = float(t)
        self.src_held = (self.src_held & held) | hold
        for l in range(self.n_lanes):
            a, b = int(self.lane_s0[l]), int(self.lane_s1[l])
            self.nr[l] = float(self.src_next[a:b].min()) if b > a else np.inf

    # ------------------------------------------------------------------------------------------- RT-5
    def _frames_equal(self, o: int, new: "FastScheduler", n: int, sec_map: np.ndarray) -> bool:
        """The frames of source o (self) and of source n (new) are the same scan: the same dwells, pointings and
        pointing geometry (direction cosines, frequency, scan bin, reference, beam width, volume)."""
        if self.src_i[o, 1] != K_FRAMES or new.src_i[n, 1] != K_FRAMES or self.src_i[o, 3] != new.src_i[n, 3]:
            return False
        fo, fn = int(self.src_i[o, 2]), int(new.src_i[n, 2])
        for q in range(int(self.src_i[o, 3])):
            a, b = fo + q, fn + q
            nd = int(self.f_nd[a])
            if nd != int(new.f_nd[b]):
                return False
            da, db = int(self.f_d0[a]), int(new.f_d0[b])
            if not (np.array_equal(self.d_dur[da:da + nd], new.d_dur[db:db + nd])
                    and np.array_equal(self.d_np[da:da + nd], new.d_np[db:db + nd])):
                return False
            if nd == 0:
                continue
            pa0, pa1 = int(self.d_p0[da]), int(self.d_p0[da + nd - 1] + self.d_np[da + nd - 1])
            pb0, pb1 = int(new.d_p0[db]), int(new.d_p0[db + nd - 1] + new.d_np[db + nd - 1])
            if pa1 - pa0 != pb1 - pb0:
                return False
            sa, sb = slice(pa0, pa1), slice(pb0, pb1)
            ps = new.p_sector[sb]
            if not (np.array_equal(self.p_uv[sa], new.p_uv[sb]) and np.array_equal(self.p_freq[sa], new.p_freq[sb])
                    and np.array_equal(self.p_bin[sa], new.p_bin[sb])
                    and np.array_equal(self.p_hpbw[sa], new.p_hpbw[sb])
                    and np.array_equal(self.p_sector[sa], np.where(ps >= 0, sec_map[np.maximum(ps, 0)], -1))
                    and self.p_ref[sa] == new.p_ref[sb]):
                return False
        return True

    def adopt(self, new: "FastScheduler", t: float) -> dict:
        """RT-5 (Realtime_pointing_model.md section 11): the running scheduler takes the plan of `new` (a FastScheduler
        flattened from the new plan, never advanced) IN PLACE at the instant t (the instant the scheduler is final
        up to), with no restart. The lanes are the same (4 faces x 2 bands); per lane the sources are matched by
        (kind, label): a matched source keeps its state (next release, frame counter, its Poisson generator: its
        remaining draws scaled to the new rate) and takes the new period, priority, service and frames; a new
        source is added (its first release one draw of its own dwell step after t); an old source no longer
        planned is idled (no release, kept in place). [D] #41: a search source whose frames changed keeps its lattice
        shift counter, its dwell index goes to the same fraction of the new frame; the wait to a matched source's next
        release is scaled to its new period (revised by the user, 14 December 2026: formerly the release was kept). Frames
        identical to those in play are reused (same indices): an update that changes nothing leaves the scheduler
        as it was. [D] #43: the pointings of new frames are appended (the released tasks, the pending looks and the
        Player's beams keep valid indices). The released tasks, slots, pauses, heat and injected stages are kept.
        Returns the counts (kept, changed, added, idled, frames and pointings appended)."""
        if (self.n_lanes != new.n_lanes or not np.array_equal(self.lane_face, new.lane_face)
                or not np.array_equal(self.lane_band, new.lane_band)):
            raise ValueError("FastScheduler.adopt: the lanes differ")
        t = float(t)
        rep = {"kept": 0, "changed": 0, "added": 0, "idled": 0, "frames_added": 0, "pointings_added": 0}
        sec_map = np.full(len(new.sector_ids), -1, np.int64)
        for j, sid in enumerate(new.sector_ids):
            if sid not in self.sector_ids:
                self.sector_ids.append(sid)
            sec_map[j] = self.sector_ids.index(sid)
        f_d0, f_nd = self.f_d0.tolist(), self.f_nd.tolist()
        d_dur, d_p0, d_np = self.d_dur.tolist(), self.d_p0.tolist(), self.d_np.tolist()
        n_p0 = len(self.p_sector)
        take: List[int] = []                         # the pointings of new appended, in order
        own_new: List[int] = []                      # per appended pointing: its source in new

        dwells = self._dwell_index()

        def append_frames(n: int) -> int:
            f0 = len(f_nd)
            for f in range(int(new.src_i[n, 2]), int(new.src_i[n, 2] + new.src_i[n, 3])):
                f_d0.append(len(d_dur))
                f_nd.append(int(new.f_nd[f]))
                for d in range(int(new.f_d0[f]), int(new.f_d0[f] + new.f_nd[f])):
                    d_dur.append(float(new.d_dur[d]))
                    q0, nq = int(new.d_p0[d]), int(new.d_np[d])
                    key = new._dwell_key(q0, nq, sec_map)
                    got = dwells.get(key)
                    if got is None:                  # (a dwell's pointings already in the table: reused, [D] #43)
                        got = dwells[key] = n_p0 + len(take)
                        take.extend(range(q0, q0 + nq))
                        own_new.extend([n] * nq)
                    d_p0.append(got)
                    d_np.append(nq)
                rep["frames_added"] += 1
            return f0

        # the merged sources, lane after lane: ("m", old, new) matched, ("i", old, None) idled, ("a", None, new) added
        order: List[Tuple[str, Optional[int], Optional[int]]] = []
        for l in range(self.n_lanes):
            news = list(range(int(new.lane_s0[l]), int(new.lane_s1[l])))
            key = {}
            for n in news:
                key.setdefault((new.src_kind[n], new.src_label[n]), n)
            used = set()
            for o in range(int(self.lane_s0[l]), int(self.lane_s1[l])):
                n = key.get((self.src_kind[o], self.src_label[o]))
                if n is not None and n not in used:
                    used.add(n)
                    order.append(("m", o, n))
                else:
                    order.append(("i", o, None))
            order.extend(("a", None, n) for n in news if n not in used)
        m = len(order)
        src_f, src_i = np.zeros((m, 6)), np.zeros((m, 6), np.int64)
        nxt, frame, idx, ppos = np.full(m, np.inf), np.zeros(m, np.int64), np.zeros(m, np.int64), np.zeros(m, np.int64)
        held, g = np.zeros(m, np.bool_), np.ones(m)
        kind_s, label_s, prio_s, sector_s = [], [], [], []
        omap = np.full(len(self.src_f), -1, np.int64)
        nmap = np.full(len(new.src_f), -1, np.int64)
        lane_s0, lane_s1 = np.zeros(self.n_lanes, np.int64), np.zeros(self.n_lanes, np.int64)
        pgen = list(self._pgen)
        prow_new: List[Tuple[int, int]] = []         # (row in self.pbuf to add, row of new.pbuf)
        lv = self.thermal.level
        last_l = -1
        for j, (how, o, n) in enumerate(order):
            if o is not None:
                omap[o] = j
            if n is not None:
                nmap[n] = j
            l = int(self.src_i[o, 0]) if o is not None else int(new.src_i[n, 0])
            if l != last_l:
                lane_s0[l] = j
                last_l = l
            lane_s1[l] = j + 1
            if how == "i":                           # (no longer planned: idle, kept in place)
                src_f[j], src_i[j] = self.src_f[o], self.src_i[o]
                frame[j], idx[j], ppos[j] = self.src_frame[o], self.src_idx[o], self.src_ppos[o]
                g[j] = self.src_g[o]
                if math.isfinite(self.src_next[o]) or self.src_held[o]:
                    rep["idled"] += 1
                kind_s.append(self.src_kind[o])
                label_s.append(self.src_label[o])
                prio_s.append(self.src_prio[o])
                sector_s.append(self.src_sector[o])
                continue
            src_f[j] = new.src_f[n]
            src_i[j] = new.src_i[n]
            src_i[j, 0] = l
            g[j] = new.src_g[n]
            kind_s.append(new.src_kind[n])
            label_s.append(new.src_label[n])
            prio_s.append(new.src_prio[n])
            sector_s.append(new.src_sector[n])
            k_new = int(new.src_i[n, 1])
            active_new = math.isfinite(float(new.src_next[n]))
            if k_new == K_FRAMES:
                if how == "m" and self._frames_equal(o, new, n, sec_map):
                    src_i[j, 2], src_i[j, 3] = self.src_i[o, 2], self.src_i[o, 3]
                else:
                    src_i[j, 2] = append_frames(n)
            # the source's state
            was_on = how == "m" and (math.isfinite(float(self.src_next[o])) or bool(self.src_held[o]))
            if how == "m" and was_on and active_new:
                nxt[j] = self.src_next[o]
                held[j] = self.src_held[o]
                frame[j], idx[j], ppos[j] = self.src_frame[o], self.src_idx[o], self.src_ppos[o]
                # [D] #41 (revised, user 14 December 2026): the wait to the next release scaled to the new period, so a
                # faster revisit acts at once and a slower one postpones it (the remaining draws of a Poisson source
                # are scaled to its new rate below)
                p_o, p_n = float(self.src_f[o, 2]), float(src_f[j, 2])
                if (k_new != K_POISSON and p_o > 0.0 and p_n > 0.0 and p_n != p_o and math.isfinite(float(nxt[j]))
                        and nxt[j] > t):
                    nxt[j] = t + (float(nxt[j]) - t) * p_n / p_o
                if k_new == K_FRAMES:
                    if self.src_i[o, 1] == K_FRAMES:
                        fo = int(self.src_i[o, 2] + self.src_frame[o] % self.src_i[o, 3])
                        fn = int(src_i[j, 2] + frame[j] % src_i[j, 3])
                        nd_o, nd_n = int(self.f_nd[fo]), int(f_nd[fn])
                        idx[j] = min(nd_n - 1, (int(self.src_idx[o]) * nd_n) // max(1, nd_o)) if nd_n > 0 else 0
                    else:
                        frame[j], idx[j] = 0, 0
                same = (np.array_equal(src_f[j], self.src_f[o]) and src_i[j, 1] == self.src_i[o, 1]
                        and src_i[j, 2] == self.src_i[o, 2] and src_i[j, 3] == self.src_i[o, 3])
                if k_new == K_POISSON:
                    row = int(self.src_i[o, 4])
                    if row >= 0:
                        rg, sc_o = pgen[row]
                        sc_n = float(new._pgen[int(new.src_i[n, 4])][1]) if new.src_i[n, 4] >= 0 else sc_o
                        if sc_n != sc_o:             # (the remaining draws at the new rate: exponential(scale))
                            self.pbuf[row, int(self.src_ppos[o]):] *= sc_n / sc_o
                            pgen[row] = (rg, sc_n)
                            same = False
                        src_i[j, 4] = row
                    else:
                        src_i[j, 4] = -1
                rep["kept" if same else "changed"] += 1
                continue
            if not active_new:                       # (planned with no load: idle)
                src_i[j, 4] = -1
                rep["idled" if was_on else "kept"] += 1
                continue
            rep["added"] += 1                        # added, or (re)activated: its first release one own draw after t
            nxt[j] = t + float(new.src_next[n])
            if k_new == K_POISSON and new.src_i[n, 4] >= 0:
                src_i[j, 4] = len(pgen)
                pgen.append(new._pgen[int(new.src_i[n, 4])])
                prow_new.append((len(pgen) - 1, int(new.src_i[n, 4])))
            elif k_new == K_POISSON:
                src_i[j, 4] = -1
            face = int(self.lane_face[l])
            if new.src_kind[n] == "search" and int(new.src_prio[n][0]) == 4 and int(lv[face]) >= 2:
                held[j], nxt[j] = True, np.inf      # (P4 shed on that face: waits, V6.56.1)
        # (the sources of lanes with none: empty ranges)
        for l in range(self.n_lanes):
            if lane_s1[l] == 0 and lane_s0[l] == 0:
                lane_s0[l] = lane_s1[l] = (lane_s1[l - 1] if l > 0 else 0)
        # the released tasks and the task after a pause keep their source (new indices)
        for l in range(self.n_lanes):
            k = int(self.hn[l])
            if k:
                s_ = self.hi[l, :k, 0]
                self.hi[l, :k, 0] = np.where(s_ >= 0, omap[np.maximum(s_, 0)], s_)
            if self.has_after[l] and self.ai[l, 0] >= 0:
                self.ai[l, 0] = omap[int(self.ai[l, 0])]
        # the Poisson draws
        if prow_new:
            add = np.zeros((len(prow_new), self.pbuf.shape[1]))
            for q, (_r, rn) in enumerate(prow_new):
                add[q] = new.pbuf[rn]
            self.pbuf = np.vstack([self.pbuf[:len(self._pgen)], add]) if len(self._pgen) else add
        self._pgen = pgen
        if not len(self.pbuf):
            self.pbuf = np.zeros((1, POIS_BLOCK))
        # the frames, dwells and pointings appended
        self.f_d0, self.f_nd = np.array(f_d0, np.int64), np.array(f_nd, np.int64)
        self.d_dur, self.d_p0, self.d_np = np.array(d_dur, float), np.array(d_p0, np.int64), np.array(d_np, np.int64)
        if take:
            tk = np.array(take, np.int64)
            ps = new.p_sector[tk]
            self.p_uv = np.concatenate([self.p_uv, new.p_uv[tk]])
            self.p_dir = np.concatenate([self.p_dir, new.p_dir[tk]])
            self.p_dir_t = list(self.p_dir_t) + [new.p_dir_t[q] for q in take]
            self.p_freq = np.concatenate([self.p_freq, new.p_freq[tk]])
            self.p_hpbw = np.concatenate([self.p_hpbw, new.p_hpbw[tk]])
            self.p_sector = np.concatenate([self.p_sector, np.where(ps >= 0, sec_map[np.maximum(ps, 0)], -1)])
            self.p_bin = np.concatenate([self.p_bin, new.p_bin[tk]])
            self.p_ref = list(self.p_ref) + [new.p_ref[q] for q in take]
            self.p_face = np.concatenate([self.p_face, new.p_face[tk]])
            self.p_src = np.concatenate([self.p_src, nmap[np.array(own_new, np.int64)]])
            rep["pointings_added"] = len(take)
        if n_p0:
            ps = self.p_src[:n_p0]
            self.p_src[:n_p0] = np.where(ps >= 0, omap[np.maximum(ps, 0)], -1)
        # the sources
        self.lane_s0, self.lane_s1 = lane_s0, lane_s1
        self.src_f, self.src_i, self.src_next = src_f, src_i, nxt
        self.src_frame, self.src_idx, self.src_ppos, self.src_held = frame, idx, ppos, held
        self.src_kind, self.src_label, self.src_prio, self.src_sector = kind_s, label_s, prio_s, sector_s
        self.src_base_period = self.src_f[:, 2].copy()
        self.src_search = np.array([k_ == "search" for k_ in kind_s], np.bool_)
        self.src_p4 = np.array([int(p_[0]) == 4 for p_ in prio_s], np.bool_)
        self.src_g = g
        self.src_face = self.lane_face[self.src_i[:, 0]] if m else np.zeros(0, np.int64)
        lvs = lv[self.src_face] if m else np.zeros(0, np.int64)
        self.src_f[:, 2] = np.where(self.src_search & (lvs >= 1), self.src_base_period * self.src_g,
                                    self.src_base_period)            # (P5 shed on its face, as _shed)
        self.thermal._pae = dict(new.thermal._pae)
        self.src_rate = np.array([self.thermal.rate_w(BANDS[int(self.lane_band[self.src_i[si, 0]])], kind_s[si],
                                                      sector_s[si]) for si in range(m)], float)
        self.src_step = self._steps()
        self.dur_max = float(max(self.dur_max, new.dur_max))
        for l in range(self.n_lanes):
            a, b = int(self.lane_s0[l]), int(self.lane_s1[l])
            self.nr[l] = float(self.src_next[a:b].min()) if b > a else np.inf
        self.lane_lim, self.lane_ratio, self.lane_harm = new.lane_lim.copy(), new.lane_ratio.copy(), new.lane_harm.copy()
        self.plans = {**self.plans, **new.plans}
        self.scans = {**self.scans, **new.scans}
        rep["frames_retired"], rep["dwells_retired"] = self._retire_frames()
        self.generation += 1
        return rep

    def _retire_frames(self) -> Tuple[int, int]:
        """(RT-PERF P6, 17 December 2026: an endless play re-lays its scans at every turn, each changed frame appended)
        The frames no source holds any more (a source's frames replaced at an adopt; an idle source keeps its own, for
        a later match and the revisit keys) and the dwells of no kept frame nor queued task (the heap's and the task
        after a pause) dropped, the kept ones renumbered in their order (each source's frames, each frame's dwells stay
        contiguous). The scheduling reads a dwell only through its frame or its queued task, the events give pointings
        (d_p0, kept: the pointings are never renumbered), so the events are the same. Returns (frames, dwells) dropped."""
        nf, nd = len(self.f_nd), len(self.d_dur)
        fr = np.flatnonzero(self.src_i[:, 1] == K_FRAMES) if len(self.src_i) else np.zeros(0, np.int64)
        keep_f = np.zeros(nf, bool)
        keep_f[_ranges(self.src_i[fr, 2], self.src_i[fr, 3])] = True
        kf = np.flatnonzero(keep_f)
        keep_d = np.zeros(nd, bool)
        keep_d[_ranges(self.f_d0[kf], self.f_nd[kf])] = True
        for l in range(self.n_lanes):
            dw = self.hi[l, :int(self.hn[l]), 1]
            keep_d[dw[dw >= 0]] = True
            if self.has_after[l] and self.ai[l, 1] >= 0:
                keep_d[int(self.ai[l, 1])] = True
        n_f, n_d = nf - len(kf), nd - int(keep_d.sum())
        if n_f == 0 and n_d == 0:
            return 0, 0
        if not len(kf) and not keep_d.any():         # (no frame left: the placeholders of a scheduler with none)
            self.f_d0, self.f_nd = np.array([0], np.int64), np.array([1], np.int64)
            self.d_dur, self.d_p0, self.d_np = np.array([0.0]), np.array([0], np.int64), np.array([0], np.int64)
            return n_f, n_d
        f_new = np.concatenate([[0], np.cumsum(keep_f)]).astype(np.int64)     # old index -> kept ones before it
        d_new = np.concatenate([[0], np.cumsum(keep_d)]).astype(np.int64)
        self.src_i[fr, 2] = f_new[self.src_i[fr, 2]]
        for l in range(self.n_lanes):
            k = int(self.hn[l])
            dw = self.hi[l, :k, 1]
            self.hi[l, :k, 1] = np.where(dw >= 0, d_new[np.maximum(dw, 0)], dw)
            if self.has_after[l] and self.ai[l, 1] >= 0:
                self.ai[l, 1] = d_new[int(self.ai[l, 1])]
        self.f_d0, self.f_nd = d_new[self.f_d0[kf]], self.f_nd[kf].copy()
        self.d_dur, self.d_p0, self.d_np = self.d_dur[keep_d].copy(), self.d_p0[keep_d].copy(), self.d_np[keep_d].copy()
        return n_f, n_d

    def _dwell_key(self, q0: int, nq: int, sec_map: Optional[np.ndarray] = None) -> bytes:
        """(RT-5) The content of the pointings q0 .. q0 + nq (direction cosines, face, frequency, beam width, scan
        bin, volume -- through sec_map for a scheduler not yet merged --, waveform reference): two dwells of the same
        key point the same beams."""
        sl = slice(q0, q0 + nq)
        ps = self.p_sector[sl]
        if sec_map is not None:
            ps = np.where(ps >= 0, sec_map[np.maximum(ps, 0)], -1)
        return b"".join((self.p_uv[sl].tobytes(), self.p_face[sl].tobytes(), self.p_freq[sl].tobytes(),
                         self.p_hpbw[sl].tobytes(), self.p_bin[sl].tobytes(), np.asarray(ps, np.int64).tobytes(),
                         "|".join(str(r) for r in self.p_ref[sl]).encode()))

    def _dwell_index(self) -> Dict[bytes, int]:
        """(RT-5) Content key -> first pointing of the dwells in the table (built once, kept up to date by adopt)."""
        idx = getattr(self, "_dwells", None)
        if idx is None:
            idx = {}
            for d in range(len(self.d_p0)):
                idx.setdefault(self._dwell_key(int(self.d_p0[d]), int(self.d_np[d])), int(self.d_p0[d]))
            self._dwells = idx
        return idx

    def live_pointings(self) -> np.ndarray:
        """(RT-5) The pointings of the frames the sources play now (the others: retired by a hot update, kept for
        the work in flight). (RT-PERF P6, 17 December 2026: the source -> frame -> dwell -> pointing ranges expanded
        on arrays, the same set as the former loops.)"""
        n = len(self.p_sector)
        live = np.zeros(n, bool)
        if not len(self.src_i):
            return live
        on = (self.src_i[:, 1] == K_FRAMES) & (np.isfinite(np.asarray(self.src_next, float))
                                               | np.asarray(self.src_held, bool))
        s = np.flatnonzero(on)
        f = _ranges(self.src_i[s, 2], self.src_i[s, 3])
        d = _ranges(self.f_d0[f], self.f_nd[f])
        p = _ranges(self.d_p0[d], self.d_np[d])
        live[p[(p >= 0) & (p < n)]] = True
        return live

    # ------------------------------------------------------------------------------------------- views
    def revisit_keys(self) -> Tuple[np.ndarray, np.ndarray]:
        """(key of each pointing, sector index of each key): the pointings at the same rank of their source's
        successive frames (the lattice shifts of one scan, scanorder.N_SHIFTS) share a key, so two looks of one key
        are the scan coming back to the same place (the revisit played, user 12 December 2026); -1: not a scan's."""
        # (RT-PERF P6, 17 December 2026: on arrays, the same result as the former loops: the raw (pointing, (source,
        # rank, beam)) list in the same order, the key numbers given in the order of first appearance, a pointing met
        # twice keeping the last one's key, the sector of a key its first pointing's)
        n = len(self.p_sector)
        key = np.full(n, -1, np.int64)
        parts = []
        for s in range(len(self.src_i)):
            if self.src_i[s, 1] != K_FRAMES:
                continue
            f0, nf = self.src_i[s, 2], self.src_i[s, 3]
            n_min = int(self.f_nd[f0:f0 + nf].min())      # (a rank only the longer frames have: not measured,
            fr = np.arange(int(f0), int(f0 + nf), dtype=np.int64)   # it comes back once in N_SHIFTS scans)
            if not len(fr):
                continue
            cnt = np.minimum(self.f_nd[fr].astype(np.int64), n_min)
            d = _ranges(self.f_d0[fr], cnt)
            r = d - np.repeat(np.asarray(self.f_d0[fr], np.int64), np.maximum(cnt, 0))
            nq = np.asarray(self.d_np[d], np.int64)
            p = _ranges(self.d_p0[d], nq)
            q = p - np.repeat(np.asarray(self.d_p0[d], np.int64), np.maximum(nq, 0))
            if len(p):
                parts.append(np.stack([p, np.full(len(p), s, np.int64), np.repeat(r, np.maximum(nq, 0)), q], axis=1))
        if not parts:
            return key, np.zeros(0, np.int64)
        raw = np.concatenate(parts)                          # (m, 4): pointing, source, rank, beam
        _u, first, inv = np.unique(raw[:, 1:], axis=0, return_index=True, return_inverse=True)
        inv = np.asarray(inv).reshape(-1)
        order = np.argsort(first, kind="stable")             # the keys in their order of first appearance
        num = np.empty(len(first), np.int64)
        num[order] = np.arange(len(first), dtype=np.int64)
        ids = num[inv]
        pts = raw[:, 0]
        up, li = np.unique(pts[::-1], return_index=True)     # (each pointing's last appearance)
        key[up] = ids[len(pts) - 1 - li]
        sec = np.asarray(self.p_sector, np.int64)[pts[first[order]]]
        return key, sec.astype(np.int64)

    def prune_slots(self, t_min: float) -> int:
        """(Endless play, 17 December 2026) The common slots that end before t_min dropped (per band, once at least
        half of them can go: amortised), when no query can reach them any more: the caller (FastEngine._round, at
        a round's start, before its snapshot) gives the earliest instant still asked (the scheduler's present, the
        pending looks and stages). The slots are in time order and do not overlap, so _blocked / slots() answer
        every query at or after t_min with the same slot. The slots dropped."""
        out = 0
        for b in range(self.sl.shape[0]):
            n = int(self.n_sl[b])
            if n == 0:
                continue
            k = int(np.searchsorted(self.sl[b, :n, 1], float(t_min), side="left"))
            if k > 0 and 2 * k >= n:
                self.sl[b, :n - k] = self.sl[b, k:n].copy()
                self.n_sl[b] = n - k
                out += k
        return out

    def forget_jobs(self, jobs) -> None:
        """(Endless play, 17 December 2026) The labels of injected tasks already executed and read (the Player,
        after its step's meters): an executed task never comes back."""
        for j in jobs:
            self._jobs.pop(int(j), None)

    def slots(self, band: str) -> np.ndarray:
        bi = BANDS.index(band)
        return self.sl[bi, :int(self.n_sl[bi])]

    def pauses(self) -> Dict[Tuple[int, str], List[Tuple[float, float]]]:
        out = {(int(self.lane_face[l]), BANDS[int(self.lane_band[l])]): [] for l in range(self.n_lanes)}
        for l, t, d in self._pauses:
            out[(int(self.lane_face[l]), BANDS[int(self.lane_band[l])])].append((t, d))
        return out

    def look_index(self, ev: Dict[str, np.ndarray], sel: Optional[np.ndarray] = None) -> Tuple[np.ndarray, np.ndarray,
                                                                                               np.ndarray]:
        """(pointing index, look id, event index) of every look of the events (in event order, then pointing order)."""
        idx = np.arange(len(ev["t_s"])) if sel is None else np.flatnonzero(sel)
        n = ev["n_looks"][idx]
        tot = int(n.sum())
        if tot == 0:
            return np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0, np.int64)
        e_of = np.repeat(idx, n)
        off = np.arange(tot) - np.repeat(np.concatenate([[0], np.cumsum(n)[:-1]]), n)
        return ev["p0"][e_of] + off, ev["look_id0"][e_of] + off, e_of

    def events_as_objects(self, ev: Dict[str, np.ndarray], sel: Optional[np.ndarray] = None) -> List["ls.Event"]:
        """The events as radar.loop.schedule.Event objects with their Look objects (the Python scheduler's output)."""
        from .interface import Look
        idx = range(len(ev["t_s"])) if sel is None else np.flatnonzero(sel).tolist()
        out = []
        for e in idx:
            s = int(ev["src"][e])
            t = float(ev["t_s"][e])
            face, band = int(ev["face"][e]), BANDS[int(ev["band"][e])]
            looks = []
            p0, lid = int(ev["p0"][e]), int(ev["look_id0"][e])
            for q in range(int(ev["n_looks"][e])):
                p = p0 + q
                looks.append(Look(look_id=lid + q, t_s=t, face=face, band=band, dir_ship=self.p_dir_t[p],
                                  freq_ghz=float(self.p_freq[p]), pol="V", waveform=self.p_ref[p],
                                  hpbw_deg=float(self.p_hpbw[p])))
            if s < 0:                                # gap E: an injected confirmation stage
                j = int(ev["job"][e])
                lab, pr = self._jobs.get(j, ("confirmation", (2, 0)))
                out.append(ls.Event(t, float(ev["duration_s"][e]), face, band, "confirm", lab, pr,
                                    float(ev["release_s"][e]), looks, j))
                continue
            out.append(ls.Event(t, float(ev["duration_s"][e]), face, band, self.src_kind[s], self.src_label[s],
                                self.src_prio[s], float(ev["release_s"][e]), looks, -1,
                                None if self.src_kind[s] == "cal" else self.src_sector[s]))
        return out
