#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RADAR PROCESS -- the radar engine of the Radar Mission Player in a process of its own (display speed, point 1, user
12 December 2026). In a thread of the display's process the engine and the display shared the Python interpreter
(GIL, note M10): at x100 the display waited for it 60-70 % of its frame and the engine for the display. No Qt here.

  run(path, t0, speed, fps, cmd_q, out_q)   the process's body: the setup of the work file (sim.radar_run.prepare,
      its progress sent), the engine (radar.loop.player.RadarPlayer on radar.loop.fastengine.FastEngine), its clock
      (radar.loop.player.PlayClock), the re-planning (sim.radar_run's replanner) and the drift meter (M18, a thread here);
      then turns as the engine thread did (ui/common/radar_layer.py before): the latest commands applied, one tick within
      a frame's wall time, the re-planning polled; after each turn what changed sent to the display.

RT-6 (Realtime_pointing_model.md section 12, 13 December 2026): model (sim.radar_run.MODELS; None: the parameter
tool.display.rt.player_model, the real-time model by default) chooses what the play plays; the real-time model's
planner is given to the player (RadarPlayer.set_planner: its updates at its check instants, inside the ticks) and the
speed asked (its rate cap); its last update is sent as the re-plan record (the model, the sky age).

Real-time truth (RTT-3, user 15 December 2026, Documentation/truth/Realtime_truth_specification.md): with
sim.stream.in_player (the default) the process owns the truth: prepare(stream=True) (no journal of the flight plan),
the stream's worker keeping the record sim.stream.lead_s ahead of the clock, the clock let advance only as far as the
record allows (PlayClock.limit: TRUTH LAG in the turn when it holds the play back), a seek restoring the stream's
checkpoint before it; the real-time model only (V8: the other models read the future). A turn carries truth_lag and,
when the run ends early (ship lost), the new end t_end.
RTT-4: the display's record: a second stream of the same scenario (the look-ahead, sim.stream.lookahead_s ahead of
the play, its own worker), its record and geometry in shared memory (truth.shared.SharedRecord); ready's info carries
its spec ("truth") and the scenario ("sc"); a turn carries its attitude events and RV records ("truth_lists") when they
changed (not in shared memory), at most every BOX_PERIOD_S. Identical to the radar's truth until an event is injected
during the play (RTT-5).

RTT-5a (user, 15 December 2026, truth/live_events.py): ("live_event", kind, t_asked, item) a manoeuvre ("manoeuvre":
impulse or burn) or an attitude waypoint ("attitude") of the ownship added during the play: its effective instant the
first sim.step_s boundary at or after the instant asked and the engine's judged horizon (RadarPlayer.judged_horizon,
V7); injected into the radar's stream (the record before it unchanged, the engine sees the new truth from its next
round) and into the display's look-ahead stream (recomputed by its worker from the event on: "predicting" until it is
lookahead_s ahead again); recorded in the operator actions (kept in memory). RTT-5a3 (user, 15 December 2026):
("remove_line", key) takes a line of OWNSHIP MANOEUVRES away (truth/live_events.LINE: an item of the scenario or a live
one): a live one not played yet is cancelled (as never taken); any other one still to come, or a burn under way (cut
short at the effective instant), by a REMOVE event, the same way as an addition. A refusal (the event's problems,
already played, no live truth) comes back in the turn ("event_refused": text); the events in force, the scenario holding
them and the lines come with the turn after each change ("live_events", "sc", "lines"; ready's info: "lines").
The Player never writes next to the mission (user, 15 December 2026, M8): the operator's actions stay in memory (the
telemetry, a radar journal, would hold them: none is written by the Player).

Commands (cmd_q): ("play",), ("pause",), ("speed", x), ("seek", t, seq), ("classify", track, identity),
("characterise", track, class), ("live_event", kind, t_asked, item), ("remove_line", key), ("datalink", up, down),
("stop",). DATALINK UP / DWN (user, 16 December 2026): ("datalink", up, down) the ship transmits its tracks / receives the
friendly objects' messages (RadarPlayer.set_datalink), the last state asked of a turn applied.
MANUAL-ID (user, 14 December 2026): ("classify", track, identity) the operator's classification of a track ("": removed)
applied at the engine's instant after the turn's seek (RadarPlayer.classify), in the order sent; the play's operator
actions kept in memory (M8: never saved next to the mission).
MANUAL-CHAR (user, 14 December 2026): ("characterise", track, class) the operator's characterisation ("": removed), the
same way (RadarPlayer.characterise), in the order sent among the classifications.
Messages (out_q): ("progress", text, fraction), ("failed", text), ("ready", info), ("turn", data), ("error", text).
A turn's data: the seek it follows (seq), the instant reached, x asked / x achieved / alert, the new plots, the new
confirmation looks and confirmation states (RadarPlayer.drain_export), the search looks started since the last turn
as beams (RadarPlayer.beams_started, the latest tool.loop.beam_max_per_frame), and a few times a second of wall time
the rates, latencies and revisit played; the plan result and the last re-plan when they change; the drift when
measured; the engine's own timings (ui/common/player_perf.py sections engine.*).
The process ends at ("stop",), or when the display's process is gone (its queue closed, or its process id dead).
"""
from __future__ import annotations

import copy
import math
import os
import sys
import queue
import threading
import time
from typing import Optional

import numpy as np

from infra.params import P

from . import track_log as _track_log

BOX_PERIOD_S = float(P.get("tool.display.radar_box_period_s"))     # the rates, latencies, revisit played sent at
#                                                                     most this often (wall time)
DRIFT_PERIOD_S = float(P.get("tool.display.radar_drift_period_s"))  # M18: the drift measured about this often (wall)

# RT-PERF P2 (17 December 2026): the live tracks cross the process boundary as one float array of what changes at
# every step (instant, position, velocity, sigmas, speed and its sigma) and, per track, the other fields only when
# they changed since they were last sent (TrackEncoder here, TrackDecoder in the display): the display rebuilds the
# same rows (the same keys in the same order, the same floats). A row of another shape is sent whole.
_TRK_FAST = ("t_s", "r_km", "v_kmps", "sigma_deg", "sigma_r_km")
_CHAR_FAST = ("speed_kmps", "sigma_speed_kmps")
_TRK_COLS = 11                 # t_s, r_km x 3, v_kmps x 3, sigma_deg, sigma_r_km, char speed_kmps, sigma_speed_kmps
_ENC = "trk1"


def _is_f(x) -> bool:
    return type(x) is float


def _split_track(d: dict):
    """(the row's fields with the fast ones set to None, their values (_TRK_COLS,)) or (d, None) when the row has
    another shape (sent whole)."""
    r, v, ch = d.get("r_km"), d.get("v_kmps"), d.get("char")
    if not (type(r) is list and len(r) == 3 and type(v) is list and len(v) == 3 and type(ch) is dict
            and all(_is_f(x) for x in r) and all(_is_f(x) for x in v)
            and all(_is_f(d.get(k)) for k in ("t_s", "sigma_deg", "sigma_r_km"))
            and all(_is_f(ch.get(k)) for k in _CHAR_FAST)):
        return d, None
    row = (d["t_s"], r[0], r[1], r[2], v[0], v[1], v[2], d["sigma_deg"], d["sigma_r_km"], ch["speed_kmps"],
           ch["sigma_speed_kmps"])
    slow = dict(d)
    for k in _TRK_FAST:
        slow[k] = None
    ch2 = dict(ch)
    for k in _CHAR_FAST:
        ch2[k] = None
    slow["char"] = ch2
    return slow, row


class TrackEncoder:
    """The engine process's side of P2: what the display already holds of each track (its slow fields as sent)."""

    def __init__(self) -> None:
        self._sent: dict = {}

    def reset(self) -> None:
        """A seek: the display starts a new copy (ui/common/radar_layer.RadarLayer.seek)."""
        self._sent.clear()

    def encode(self, tracks) -> dict:
        n = len(tracks)
        ids = np.zeros(n, np.int64)
        fast = np.full((n, _TRK_COLS), np.nan)
        whole = np.zeros(n, bool)
        slow_new: dict = {}
        seen = set()
        for i, d in enumerate(tracks):
            tid = int(d["track"])
            ids[i] = tid
            seen.add(tid)
            slow, row = _split_track(d)
            if row is None:
                whole[i] = True
                slow_new[tid] = d
                self._sent.pop(tid, None)
                continue
            fast[i] = row
            if tid not in self._sent or self._sent[tid] != slow:
                self._sent[tid] = copy.deepcopy(slow)    # (compared later against what was sent, not a live object)
                slow_new[tid] = slow
        for tid in [x for x in self._sent if x not in seen]:
            del self._sent[tid]
        return {"enc": _ENC, "ids": ids, "fast": fast, "whole": whole, "slow": slow_new}


class TrackDecoder:
    """The display's side of P2: the rows rebuilt from the array and the slow fields held."""

    def __init__(self) -> None:
        self._slow: dict = {}

    def decode(self, msg) -> list:
        if not (isinstance(msg, dict) and msg.get("enc") == _ENC):
            return msg                                   # (a list of rows: sent whole, the former format)
        slow_new = msg["slow"]
        self._slow.update(slow_new)
        out = []
        ids, fast, whole = msg["ids"], msg["fast"], msg["whole"]
        for i in range(len(ids)):
            tid = int(ids[i])
            s = self._slow[tid]
            if whole[i]:
                out.append(s)
                continue
            f = fast[i].tolist()
            d = dict(s)
            d["t_s"] = f[0]
            d["r_km"] = [f[1], f[2], f[3]]
            d["v_kmps"] = [f[4], f[5], f[6]]
            d["sigma_deg"], d["sigma_r_km"] = f[7], f[8]
            ch = dict(s["char"])
            ch["speed_kmps"], ch["sigma_speed_kmps"] = f[9], f[10]
            d["char"] = ch
            out.append(d)
        keep = {int(x) for x in ids.tolist()}
        for tid in [x for x in self._slow if x not in keep]:
            del self._slow[tid]
        return out


class _Events:
    """The engine's timings (Timed's log), sent with the next turn."""

    def __init__(self):
        self._lock = threading.Lock()
        self.rows: list = []

    def add(self, name: str, wall_s: float, cpu_s: float) -> None:
        with self._lock:
            self.rows.append((name, wall_s, cpu_s))

    def take(self) -> list:
        with self._lock:
            out, self.rows = self.rows, []
            return out


class _Drift(threading.Thread):
    """M18: the drift of the world from the plan at the engine's instant, about once per DRIFT_PERIOD_S."""

    def __init__(self, meter, player, clock):
        super().__init__(daemon=True, name="radar-drift")
        self.meter, self.player, self.clock = meter, player, clock
        self._stop = threading.Event()
        self.value = None
        self.error: Optional[str] = None

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        last_t = None
        try:                                         # (performance, 22 December 2026: this thread's sky sums on one
            import numba                             #  thread -- numba's setting is per thread; each direction's sum
            numba.set_num_threads(1)                 #  is its own, the same bits -- so that a value shown once a
        except Exception:  # noqa: BLE001            #  second does not wake the whole pool, which then spins)
            pass
        while not self._stop.is_set():
            t = float(self.clock.t)
            if t != last_t:
                try:
                    att = self.meter.attitude_deg(t)
                    sky = self.meter.sky_db(t, self.player.recent_looks())
                    self.value = (t, att, sky)
                    last_t = t
                except Exception as exc:             # (shown in the box; the thread stops)
                    self.error = f"{type(exc).__name__}: {exc}"
                    return
            self._stop.wait(DRIFT_PERIOD_S)


def le_lines(stream) -> list:
    """RTT-5a3: the lines of OWNSHIP MANOEUVRES (truth/live_events.lines) of a stream's run."""
    from truth import live_events as le
    return le.lines(stream.base_sc, stream.events)


def _lists_key(look) -> tuple:
    """RT-PERF P4 (17 December 2026): what changes whenever the look-ahead's attitude events or RV records may have
    changed: its epoch (a seek, a live event taken up), its run (a rebuild) and its propagated time."""
    return int(look.epoch), id(look.sim), float(look.sim.t)


def _truth_lists(look, worker) -> dict:
    """RTT-4: the look-ahead record's attitude events and RV records (not in shared memory). RT-PERF P4: only what
    the worker may change read under its lock (the events' lists copied, the RV records built), the rows built
    outside it."""
    with worker.lock:
        sim = look.sim
        rows = sim.rows
        raw = [(rows[i].id, list(sim.flyers[i].events)) for i in sim.att_rows]
        rv = sim.rv_record()
    return {"att_events": [dict(e, id=rid) for rid, evs in raw for e in evs], "rv": rv}


def _retake(look, t_change: float) -> None:
    """(audit 5 C2, 17 December 2026) The look-ahead's run taken up again from its last checkpoint strictly before
    t_change with the live events it holds (truth.stream.TruthStream._rebuild, as inject without a new event): the
    RVs guided on the radar -> RV feed computed again with the messages received since, their self-destructions
    included. The caller holds the worker's lock."""
    fn = getattr(look, "retake", None)
    if fn is not None:
        fn(float(t_change))
    else:
        look._rebuild(list(look.events), float(t_change))


def _parent_alive() -> bool:
    import multiprocessing as mp
    par = mp.parent_process()
    return True if par is None else par.is_alive()


def run(path: str, t0_s: float, speed: float, fps: int, cmd_q, out_q, parent_pid: int,
        model: Optional[str] = None) -> None:
    """The engine process (see the module's text)."""
    def send(*msg) -> None:
        out_q.put(msg)

    try:
        from radar.loop.engine import tables_cache_path
        from radar.loop.fastengine import FastEngine
        from radar.loop.player import PlayClock, RadarPlayer
        from truth import radar_drift as rd
        from sim import radar_run as rr
        from ui.common.player_perf import ENABLED as PERF_ON, Timed
        from radar.loop.replan import PLAYER_MODEL
        model = PLAYER_MODEL if model is None else str(model)
        from truth.stream import stream_settings
        settings = stream_settings()
        stream = settings["in_player"]
        asked = model
        if stream:                                   # (V8: the real-time model only on a truth played live)
            model = "realtime"
        from sim import document                     # (E3, user 16 December 2026: no watch volume, said plainly)
        try:
            n_vol = len(document.load(path).mission.get("sectors") or [])
        except (OSError, ValueError):
            n_vol = -1                               # (prepare says what is wrong with the file)
        if n_vol == 0:
            raise rr.RadarRunError("the mission has no watch volume: define at least one in the Mission Preparation")
        setup = rr.prepare(path, progress_cb=lambda s, f: send("progress", str(s), float(f)),
                           stage_cb=lambda s: send("progress", str(s), -1.0), model=model, stream=stream)
        if stream and asked != "realtime":
            setup.notice = (f"Truth propagated live: the real-time model is played ({asked} reads the future). "
                            + setup.notice).strip()
        tp = tables_cache_path(setup.plan_cache)
        send("progress", "look tables and engine", -1.0)
        player = RadarPlayer(lambda: FastEngine(setup.inputs, setup.mission, seed=setup.seed, tables_path=tp))
        from sim.datalink import UplinkSource        # (uplink: the friendly objects' own positions, truth read at each call)
        player.set_uplink(UplinkSource(lambda: (setup.oracle.sc, setup.oracle.truth)))
        from sim.rv_link import RvSource             # (RV-3: the radar -> RV guidance feed, the truth consuming it)
        rv_src = RvSource(lambda: setup.world.stream.sc if setup.world is not None else None)   # own launch log only
        if setup.world is not None:
            rv_src.set_rv_over(setup.world.rv_over)  # current truth only, under the stream lock
        rv_dirty: list = [None]                      # (audit 5 C2) the earliest feed message since the last retake
        _rv_push = rv_src.push

        def rv_push(messages) -> None:               # (the feed's messages noted for the look-ahead, then pushed)
            msgs = list(messages)
            if msgs:
                t_m = min(float(m["t_s"]) for m in msgs)
                rv_dirty[0] = t_m if rv_dirty[0] is None else min(rv_dirty[0], t_m)
            _rv_push(msgs)
        rv_src.push = rv_push
        player.set_rv_source(rv_src)
        # (the mission plans at their instants; without them RULES LIGHT online: Mission_plans_specification.md)
        replanner = setup.replanner(background=True)
        # RT-PERF P10 (17 December 2026): the drift meter, the radar's truth worker and the display's look-ahead
        # built and started BEFORE the start live plan is waited for (it is computed in its own process): their work
        # overlaps the wait (the truth streams are deterministic: the same records whatever the moment they run)
        send("progress", "drift meter (the sky of the plan)", -1.0)
        meter = rd.DriftMeter(setup.oracle.sc, setup.oracle.truth, float(setup.inputs.meta["t_nav_s"]),
                              rd.plan_rx_sll_db(setup.inputs.plan["result"]))
        world = setup.world
        look = look_w = None
        if world is not None:                        # (RTT-3: its views renewed with the oracle's)
            world.readers.append(meter)
            # (RV-3: the truth ahead feeds its RVs on the feed; RV-4: the self-destructions; set before its worker runs)
            world.stream.set_target_supply(rv_src.supply, rv_src.lost)
            world.start_worker()
            world.worker.cap_fn = rv_src.feed_horizon    # (audit 5 C1: the truth computes up to the feed's
                                                         #  horizon while a track-sourced RV is in flight)
            from truth import shared as tsh          # RTT-4: the display's look-ahead record, shared
            from truth.stream import StreamWorker, TruthStream
            send("progress", "real-time truth: the display's look-ahead record", -1.0)
            look = TruthStream(world.sc, with_geometry=True)
            look.set_target_supply(rv_src.supply, rv_src.lost)   # (RV-3: the display's look-ahead guides on the same feed)
            look_rec = tsh.SharedRecord(look)
            look_w = StreamWorker(look, lead_s=settings["lookahead_s"]).start()
        if setup.model == "realtime":                  # (RT-6: the live plan of the start adopted here)
            send("progress", "Start live plan: volumes", 0.0)
            hot = getattr(replanner, "hot", None)
            if hot is not None and hasattr(hot, "on_progress"):   # (RT-PERF A5: the start and a seek, waited for)
                hot.on_progress = lambda text, f: send("progress", str(text), float(f))
            replanner.speed = float(speed)
            player.set_planner(replanner)
        from radar.loop import replan as lr          # (C2: the own ship's change instants of the scenario loaded)
        base_instants = lr.ship_change_instants(setup.oracle.sc)
    except Exception as exc:                        # (RadarRunError, PlanError and any other: shown, never raised)
        send("failed", f"{type(exc).__name__}: {exc}")
        return

    duration = float(setup.duration_s)
    if t0_s > 0.0:
        if world is not None:
            world.seek(min(float(t0_s), duration))
            look_w.seek(min(float(t0_s), duration))
        player.restart(min(float(t0_s), duration))
    player.start_export()
    frame = 1.0 / max(int(fps), 1)
    # (a process of its own: the whole frame's wall time for the engine, no share left to a display)
    endless = not math.isfinite(duration)            # (DW-5b: no end date: the clock ends at the ship's loss only)
    clock = PlayClock(player, speed=float(speed), t_end_s=None if endless else duration, budget_s=frame)
    if world is not None:
        clock.limit = world.allow
    t_end_sent = duration
    drift = _Drift(meter, player, clock)
    drift.start()
    period = float(getattr(getattr(replanner, "grid", None), "period", 0.0) or 0.0) if replanner is not None else 0.0
    if setup.model == "realtime":
        replanner.speed = float(clock.speed)
    info = {"duration_s": None if endless else duration, "seed": setup.seed, "notice": setup.notice, "t": float(clock.t),
            "speed": float(clock.speed), "replan_period_s": period, "plan_set": setup.plan_set, "model": setup.model}
    refused: list = []
    events_changed = False
    nxt = [0]                                        # (RTT-5a: the live events' numbering in this play)

    def ship_events() -> None:
        """C2 (17 December 2026, a model behaviour change): the real-time model's trigger "ship" told of the own
        ship's commands in force -- the scenario's and the live ones (a manoeuvre, an attitude waypoint, a line taken
        away) --, after each live event and after a seek (the live events after it dropped); the scenario's own
        instants when no live event is in force."""
        if world is None or replanner is None or not hasattr(replanner, "set_change_instants"):
            return
        st_ = world.stream
        replanner.set_change_instants(lr.ship_change_instants(st_.sc) if st_.events else base_instants)

    def live_op(op) -> str:
        """RTT-5a: a live event added or cancelled; the reason when refused ("" when done)."""
        from truth import live_events as le
        if world is None:
            return "live events need the truth propagated live (sim.stream.in_player)"
        horizon = player.judged_horizon()
        if op[0] == "live_event":
            _c, kind, t_req, item = op
            t_eff = le.effective_t(float(t_req), horizon, float(world.sc["meta"]["step_s"]))
            item = dict(item)
            if kind == "launch":                     # (user 16 Dec 2026, P2: authorised now, leaving prep_delay_s later)
                item["t_auth_s"], t_eff = le.launch_times(t_eff, float(world.sc["meta"]["step_s"]))
            ev = le.event(nxt[0] + 1, str(kind), float(t_req), t_eff, item)
            try:
                tgt = item.get("target")
                if kind == "launch" and isinstance(tgt, dict) and tgt.get("source") == "track":
                    player.prime_rv_feed([int(tgt["id"])])   # (RV-3: the feed covers the truth's 10 s rebuild)
                with world.worker.lock:
                    world.stream.inject(ev)
            except ValueError as exc:
                return f"{kind} refused: {exc}"
            nxt[0] += 1
            world._view()
            with look_w.lock:                        # (the display's record recomputed by its worker from there)
                look.inject(ev, upto=min(t_eff + world.lead, look.duration))
            look_w.set_play(float(clock.t))
            player.operator.record_event(ev)
            ship_events()
            return ""
        key = str(op[1])                             # (RTT-5a3: a line taken away)
        st = world.stream
        ln = next((x for x in le.lines(st.base_sc, st.events) if x["key"] == key), None)
        if ln is None:
            return f"no manoeuvre {key} in the run"
        if ln["ref"]["src"] == "live" and ln["t_s"] > horizon + 1e-9 and ln["kind"] != "launch":
            # (a live one still to come: as never taken; DW-4 L7: a launch is cancelled in place, the RVs launched
            #  after it keep their numbers)
            eid = int(ln["ref"]["id"])
            with world.worker.lock:
                st.cancel(eid)
            world._view()
            with look_w.lock:
                look.cancel(eid, upto=min(ln["t_s"] + world.lead, look.duration))
            look_w.set_play(float(clock.t))
            player.operator.remove_event(eid)
            ship_events()
            return ""
        step = float(world.sc["meta"]["step_s"])
        if ln["t_s"] > horizon + 1e-9:                # still to come: gone from its own instant
            t_eff = float(ln["t_s"])
        else:                                        # under way (a burn): cut short at the effective instant
            t_eff = le.effective_t(horizon, horizon, step)
        ev = le.remove_event(nxt[0] + 1, ln, t_eff)
        try:
            with world.worker.lock:
                st.inject(ev)
        except ValueError as exc:
            return f"removal refused: {exc}"
        nxt[0] += 1
        world._view()
        with look_w.lock:
            look.inject(ev, upto=min(t_eff + world.lead, look.duration))
        look_w.set_play(float(clock.t))
        player.operator.record_event(ev)
        ship_events()
        return ""

    def retake_look(t: float) -> None:
        """(Audit 5 C2, 17 December 2026: display only) The feed changed since the look-ahead computed its RVs'
        guidance (a newer state of an engaged track, a drop: a self-destruction): its run taken up again from the
        first truth instant the change reaches (a message sent at t_s is read from t_s + sim.stream.lead_s), when it
        has computed that far already, once it has caught up with its previous retake (no new value: its own lead
        and chunk); before it, the record unchanged."""
        if rv_dirty[0] is None or look is None:
            return
        caught_up = look.done or look.t_avail >= min(look.duration, t + look_w.lead_s) - look_w.chunk_s
        if not caught_up:
            return
        from sim.rv_link import LEAD_S
        t_change = max(0.0, float(rv_dirty[0]) + LEAD_S)
        rv_dirty[0] = None
        with look_w.lock:
            if t_change < look.t_sim - 1e-9:         # (not computed that far yet: it reads the feed as it goes)
                _retake(look, t_change)
                look.advance_to(min(max(t, 0.0), look.duration))   # (the record readable up to the play again)
        look_w.set_play(float(t))

    lists_sent = None
    lists_key = None
    if look is not None:                             # (RTT-4: the display reads the look-ahead record)
        info["truth"], info["sc"] = look_rec.spec(), world.sc
        info["lines"] = le_lines(world.stream)       # (RTT-5a3: the scenario's own manoeuvres from the start)
        lists_key = _lists_key(look)
        lists_sent = _truth_lists(look, look_w)
        info["truth_lists"] = lists_sent
    send("ready", info)
    trk_log = _track_log.new_log(os.path.splitext(path)[0] + ".track_events.txt")   # (user, 18 Dec 2026: None when perf_log is off)
    if trk_log is not None:                          # (the tracker's own events of every step, with its causes)
        _take0 = player._take

        def _take_logged(st, _t0=_take0, _lg=trk_log):
            for e in getattr(st, "track_events", ()):
                _lg.push(e)
            _lg.load(st, player.thermal())              # (19 Dec 2026: the load of the faces, one LOAD line a second)
            _t0(st)
        player._take = _take_logged
    ev = _Events() if PERF_ON else None       # (tool.display.perf_log off: no row collected nor sent; Timed(None) no-op)
    seq = 0
    t_sent = float(clock.t)                          # the search looks sent up to here
    box_wall = 0.0
    plan_sent = None
    replan_sent = None
    drift_sent = (None, None)
    uplink_sent: dict = {}                           # (uplink: the friendly objects' messages last sent)
    trk_enc = TrackEncoder()                         # (RT-PERF P2: what the display holds of the tracks)
    sampler = None
    if ev is not None:                               # (user, 19 Dec 2026: where the machine time of the engine goes)
        from ui.common import engine_sampler
        sampler = engine_sampler.start(os.path.splitext(path)[0] + ".engine_profile.txt")

        def _timed(obj, attr: str, name: str) -> None:
            """obj.attr wrapped in a Timed section (an instance's or a class's method; no effect on its result)."""
            fn = getattr(obj, attr, None)
            if fn is None:
                return

            def wrapped(*a, _fn=fn, **k):
                with Timed(ev, name):
                    return _fn(*a, **k)
            setattr(obj, attr, wrapped)
        _timed(FastEngine, "_round", "engine.round")          # the schedule / looks / detections / tracker rounds
        _timed(FastEngine, "_step", "engine.step_pack")        # the step's gathering and the tracker's snapshot
        _timed(player, "_take", "engine.take")                  # what a step added, kept and exported
        _timed(player, "_flush_tracks", "engine.flush_tracks")
        _timed(player, "beams_started", "engine.beams")
        _timed(player, "uplink_picture", "engine.uplink")
        _timed(trk_enc, "encode", "engine.trk_encode")
        if replanner is not None:
            _timed(replanner, "check", "engine.plan_check")
            _timed(replanner, "ready", "engine.plan_ready")
    last_rec = None
    # (performance, 22 December 2026, the play's start) True while nothing was played nor changed since the engine
    # and its start plan were built at clock.t: a seek to that same instant (the display sends one at "ready") would
    # rebuild the same engine and compute the same start plan a second time; it is then not carried out
    untouched = True
    check_wall = time.perf_counter()
    try:
        while True:
            cmd: dict = {}
            try:
                while True:
                    m = cmd_q.get_nowait()
                    if m[0] == "stop":
                        return
                    if m[0] == "seek":
                        cmd["seek"], seq = float(m[1]), int(m[2])
                    elif m[0] == "speed":
                        cmd["speed"] = float(m[1])
                    elif m[0] in ("play", "pause"):
                        cmd["play"] = m[0] == "play"
                    elif m[0] == "datalink":              # (DATALINK UP / DWN: the last state asked)
                        cmd["datalink"] = (bool(m[1]), bool(m[2]))
                    elif m[0] in ("classify", "characterise", "active_tracking"):   # (MANUAL-ID / MANUAL-CHAR / AT:
                                                                    #  one queue, in order)
                        cmd.setdefault("classify", []).append((int(m[1]), str(m[2] or ""), m[0]))
                    elif m[0] in ("live_event", "remove_line"):    # (RTT-5a: in the order sent)
                        cmd.setdefault("live", []).append(tuple(m))
            except queue.Empty:
                pass
            except (EOFError, OSError):
                return
            t_turn = time.perf_counter()
            if t_turn - check_wall > 1.0:            # (the display's process gone: this one ends)
                check_wall = t_turn
                if not _parent_alive():
                    return
            try:
                if "datalink" in cmd:
                    player.set_datalink(*cmd["datalink"])
                if "speed" in cmd:
                    clock.set_speed(cmd["speed"])
                    if setup.model == "realtime":    # (RT-6: the rate cap counts with the speed asked)
                        replanner.speed = float(clock.speed)
                if "seek" in cmd and untouched and abs(float(cmd["seek"]) - float(clock.t)) < 1e-9:
                    rv_dirty[0] = None               # (the engine is already the one a seek to this instant builds:
                    trk_enc.reset()                  #  only the display's side of a seek)
                    t_sent = float(clock.t)
                    player.drain_export()
                elif "seek" in cmd:
                    if world is not None:
                        # (audit 5 C1: the feed's picture reset FIRST (player.restart), the streams recomputed
                        #  after with the fresh picture: otherwise the workers refill [t0, t0 + lead] with the
                        #  stale pre-seek messages before the reset lands, and that stretch is never recomputed)
                        rv_src.reset(max(0.0, float(cmd["seek"])))     # (audit 2 M5: the feed first, then the truth
                        world.seek(min(cmd["seek"], world.duration))   #  streams, then the engine, whose restart
                        look_w.seek(min(cmd["seek"], world.duration))  #  reads the views at t0: a seek forward
                        clock.seek(cmd["seek"])                        #  never reads the views of before)
                        ship_events()                # (C2: the live events after the instant dropped)
                    else:
                        clock.seek(cmd["seek"])
                    rv_dirty[0] = None               # (the feed restarts with the radar: RvSource.reset)
                    trk_enc.reset()                  # (P2: the display's copy starts again, RadarLayer.seek)
                    if replanner is not None and setup.model != "realtime":
                        replanner.reset()            # (P6: the plan in progress dropped, t_nav's until the next)
                    t_sent = float(clock.t)
                    player.drain_export()
                if cmd.get("classify") or cmd.get("live") or "datalink" in cmd:
                    untouched = False
                for tid, val, what in cmd.get("classify", ()):    # (MANUAL-ID / MANUAL-CHAR: applied and recorded
                    if what == "characterise":                        # at the engine's instant)
                        player.characterise(tid, val)
                    elif what == "active_tracking":
                        player.active_tracking(tid, val)
                    else:
                        player.classify(tid, val)
                for op in cmd.get("live", ()):         # (RTT-5a: after the seek, at the engine's judged horizon)
                    why = live_op(op)
                    if why:
                        refused.append(why)
                    events_changed = True
                if "seek" in cmd and world is not None:
                    events_changed = True              # (a seek back drops the live events after it)
                # (M8, user 15 December 2026: the Player never writes next to the mission; the actions stay in
                #  player.operator, in memory)
                if cmd.get("play") is True and not clock.playing:
                    clock.play()
                elif cmd.get("play") is False:
                    clock.pause()
                if clock.playing:
                    untouched = False
                    with Timed(ev, "engine.tick"):
                        clock.tick()
                    if replanner is not None:        # P6: the next plan launched / swapped in
                        with Timed(ev, "engine.replan"):
                            rec = replanner.poll(player, setup.seed)
                        if rec is not None:
                            last_rec = rec
            except Exception as exc:                 # (shown by the layer; the process stops)
                send("error", f"{type(exc).__name__}: {exc}")
                return
            t = float(clock.t)
            data = {"seq": seq, "t": t, "speed": float(clock.speed), "achieved": clock.achieved,
                    "alert": bool(clock.alert), "playing": bool(clock.playing)}
            n_base = 6
            if refused:                              # (RTT-5a)
                data["event_refused"] = "\n".join(refused)
                refused.clear()
            if events_changed and world is not None:
                data["live_events"] = [dict(e) for e in world.stream.events]
                data["lines"] = le_lines(world.stream)
                data["sc"] = world.stream.sc
                events_changed = False
            if world is not None:                    # (RTT-3: TRUTH LAG; the run's end brought in, ship lost)
                data["truth_lag"] = bool(world.lag and clock.playing)
                data["horizon"] = float(player.judged_horizon())   # (RTT-5a2: the live draft's earliest instant)
                n_base += 2
                if world.done and world.duration < t_end_sent - 1e-9:
                    t_end_sent = clock.t_end_s = world.duration
                    data["t_end"] = t_end_sent
                look_w.set_play(t)
                if look_w.error is not None:
                    raise RuntimeError(f"look-ahead stream: {type(look_w.error).__name__}: {look_w.error}")
            with Timed(ev, "engine.send"):
                exp = player.drain_export()
                if trk_log is not None and exp.get("tracks") is not None:   # (the track events of the run, a text file)
                    trk_log.update(t, exp["tracks"], getattr(getattr(getattr(player, "_eng", None), "cm", None), "tm", None)
                                   and player._eng.cm.tm.coast)
                if exp.get("tracks") is not None:    # (RT-PERF P2: the array and the slow fields that changed)
                    exp["tracks"] = trk_enc.encode(exp["tracks"])
                if exp["plots"] or exp["conf"] or exp["status"] or exp.get("tracks") is not None:
                    data["export"] = exp
                pic = player.uplink_picture(t)              # (uplink: sent when it changed)
                if pic != uplink_sent:
                    uplink_sent = data["uplink"] = pic
                if t > t_sent:                       # (RT-PERF P3: a few numbers per look, expanded by the display)
                    b_f, b_du, b_dv, b_k, b_s, b_uv, rng, b0, b1 = player.beams_started(t_sent, t, params=True)
                    t_sent = t
                    if len(rng):
                        data["beams"] = {"v": 2, "face": np.asarray(b_f, np.int8), "du": np.asarray(b_du, float),
                                         "dv": np.asarray(b_dv, float), "kind": np.asarray(b_k, np.int8),
                                         "sub": np.asarray(b_s, np.int8), "uv": np.asarray(b_uv, float),
                                         "rng": np.asarray(rng, float), "t0": np.asarray(b0, float),
                                         "t1": np.asarray(b1, float)}
                now = time.perf_counter()
                if now - box_wall >= BOX_PERIOD_S:
                    box_wall = now
                    data["box"] = (player.rates(), player.latency(), player.played_rr(), player.thermal(),
                                   player.live_load())
                    data["trk_ev"] = list(player._trk_ev)       # (gap F: the track events of the window)
                    data["link"] = player.datalink(t)           # (data link: tracks received, last message)
                    res = player.plan_result()
                    if res is not plan_sent:
                        plan_sent = res
                        data["plan_result"] = res
                    if last_rec is not replan_sent:
                        replan_sent = last_rec
                        data["replan"] = last_rec
                    if look is not None:             # (RTT-4: the lists the shared record lacks, when changed)
                        retake_look(t)               # (audit 5 C2: the look-ahead's RVs on the newer feed)
                        k_ = _lists_key(look)
                        if k_ != lists_key:          # (RT-PERF P4: built again only when the record may have
                            lists_key = k_           #  changed, compared outside the worker's lock)
                            lists = _truth_lists(look, look_w)
                            if lists != lists_sent:
                                lists_sent = data["truth_lists"] = lists
                    dv = (drift.value, drift.error)
                    if dv[0] is not drift_sent[0] or dv[1] != drift_sent[1]:
                        drift_sent = dv
                        data["drift"] = dv
            rows = ev.take() if ev is not None else None
            if rows:
                data["perf"] = rows
            if len(data) > n_base or clock.playing or "seek" in cmd or "speed" in cmd or "play" in cmd:
                send("turn", data)
            if clock.playing:
                w = time.perf_counter()
                left = frame - (w - t_turn)               # (performance, 22 December 2026: a turn that used its whole
                time.sleep(left if left > 0.001 else 0.0)   # frame only yields to the other threads, no 1 ms wait)
                if ev is not None:
                    ev.add("engine.sleep", time.perf_counter() - w, 0.0)
            else:
                time.sleep(0.02)
    except Exception as exc:                         # (audit 2 N2: the sending part and the look-ahead worker's
        send("error", f"{type(exc).__name__}: {exc}")  #  error were outside the try: shown, never silent)
    finally:
        drift.stop()
        if sampler is not None:
            sampler.stop()
        if trk_log is not None:
            trk_log.close()
        if world is not None:
            world.stop()
            look_w.stop()
        if replanner is not None:
            try:
                replanner.close()
            except Exception:  # noqa: BLE001 -- closing on the way out
                pass


def main_entry(path, t0_s, speed, fps, cmd_q, out_q, parent_pid, model=None) -> None:
    """The process's target: the app folder on the path is the parent's (multiprocessing spawn)."""
    try:
        run(path, t0_s, speed, fps, cmd_q, out_q, parent_pid, model)
    except BaseException as exc:                    # (19 Dec 2026: an exception leaving run() ended the process silently, the
        import traceback                            #  os._exit below hid it: the display waited for turns that never came)
        tb = traceback.format_exc()
        sys.stderr.write(tb)
        try:
            out_q.put(("error", f"engine process: {type(exc).__name__}: {exc}\n{tb[-1500:]}"))
        except Exception:  # noqa: BLE001
            pass
    finally:
        try:
            import multiprocessing as mp
            for c in mp.active_children():           # (the re-planning's pool: a plan in progress not waited for)
                c.terminate()
        except Exception:  # noqa: BLE001
            pass
        try:
            out_q.put(("exit",))
            out_q.close()
            out_q.join_thread()                     # (what is queued sent before the end)
        except Exception:  # noqa: BLE001
            pass
        os._exit(0)                                 # (the re-planning's pool not waited for)
