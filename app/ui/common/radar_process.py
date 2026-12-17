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

import math
import os
import queue
import threading
import time
from typing import Optional

import numpy as np

BOX_PERIOD_S = 0.25            # the rates, latencies and revisit played sent at most this often (wall time)
DRIFT_PERIOD_S = 1.0           # M18: the drift measured about this often (wall time)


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


def _truth_lists(look, worker) -> dict:
    """RTT-4: the look-ahead record's attitude events and RV records (not in shared memory)."""
    with worker.lock:
        sim = look.sim
        rows = sim.rows
        return {"att_events": [dict(e, id=rows[i].id) for i in sim.att_rows for e in sim.flyers[i].events],
                "rv": sim.rv_record()}


def _parent_alive(pid: int) -> bool:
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
        from ui.common.player_perf import Timed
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
        player.set_rv_source(rv_src)
        # (the mission plans at their instants; without them RULES LIGHT online: Mission_plans_specification.md)
        replanner = setup.replanner(background=True)
        if setup.model == "realtime":                  # (RT-6: the live plan of the start adopted here)
            send("progress", "Start live plan: volumes", 0.0)
            hot = getattr(replanner, "hot", None)
            if hot is not None and hasattr(hot, "on_progress"):   # (RT-PERF A5: the start and a seek, waited for)
                hot.on_progress = lambda text, f: send("progress", str(text), float(f))
            replanner.speed = float(speed)
            player.set_planner(replanner)
        send("progress", "drift meter (the sky of the plan)", -1.0)
        meter = rd.DriftMeter(setup.oracle.sc, setup.oracle.truth, float(setup.inputs.meta["t_nav_s"]),
                              rd.plan_rx_sll_db(setup.inputs.plan["result"]))
        world = setup.world
        look = look_w = None
        if world is not None:                        # (RTT-3: its views renewed with the oracle's)
            world.readers.append(meter)
            world.start_worker()
            world.stream.set_target_supply(rv_src.supply, rv_src.lost)   # (RV-3: the truth ahead feeds its RVs on the feed; RV-4: the self-destructions)
            from truth import shared as tsh          # RTT-4: the display's look-ahead record, shared
            from truth.stream import StreamWorker, TruthStream
            send("progress", "real-time truth: the display's look-ahead record", -1.0)
            look = TruthStream(world.sc, with_geometry=True)
            look.set_target_supply(rv_src.supply, rv_src.lost)   # (RV-3: the display's look-ahead guides on the same feed)
            look_rec = tsh.SharedRecord(look)
            look_w = StreamWorker(look, lead_s=settings["lookahead_s"]).start()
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
        return ""

    lists_sent = None
    if look is not None:                             # (RTT-4: the display reads the look-ahead record)
        info["truth"], info["sc"] = look_rec.spec(), world.sc
        info["lines"] = le_lines(world.stream)       # (RTT-5a3: the scenario's own manoeuvres from the start)
        lists_sent = _truth_lists(look, look_w)
        info["truth_lists"] = lists_sent
    send("ready", info)
    ev = _Events()
    seq = 0
    t_sent = float(clock.t)                          # the search looks sent up to here
    box_wall = 0.0
    plan_sent = None
    replan_sent = None
    drift_sent = (None, None)
    uplink_sent: dict = {}                           # (uplink: the friendly objects' messages last sent)
    last_rec = None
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
                if not _parent_alive(parent_pid):
                    return
            try:
                if "datalink" in cmd:
                    player.set_datalink(*cmd["datalink"])
                if "speed" in cmd:
                    clock.set_speed(cmd["speed"])
                    if setup.model == "realtime":    # (RT-6: the rate cap counts with the speed asked)
                        replanner.speed = float(clock.speed)
                if "seek" in cmd:
                    if world is not None:            # (RTT-3: back: the stream's checkpoint; on: computed up to it)
                        world.seek(min(cmd["seek"], world.duration))
                        look_w.seek(min(cmd["seek"], world.duration))
                    clock.seek(cmd["seek"])          # (RT-6: the player's planner reset and checked there)
                    if replanner is not None and setup.model != "realtime":
                        replanner.reset()            # (P6: the plan in progress dropped, t_nav's until the next)
                    t_sent = float(clock.t)
                    player.drain_export()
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
                if exp["plots"] or exp["conf"] or exp["status"] or exp.get("tracks") is not None:
                    data["export"] = exp
                pic = player.uplink_picture(t)              # (uplink: sent when it changed)
                if pic != uplink_sent:
                    uplink_sent = data["uplink"] = pic
                if t > t_sent:
                    base, d, rng, face, b0, b1 = player.beams_started(t_sent, t)
                    t_sent = t
                    if len(rng):
                        data["beams"] = (base.astype(np.float32), d.astype(np.float32), np.asarray(rng, float),
                                         np.asarray(face), np.asarray(b0, float), np.asarray(b1, float))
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
                        lists = _truth_lists(look, look_w)
                        if lists != lists_sent:
                            lists_sent = data["truth_lists"] = lists
                    dv = (drift.value, drift.error)
                    if dv[0] is not drift_sent[0] or dv[1] != drift_sent[1]:
                        drift_sent = dv
                        data["drift"] = dv
            rows = ev.take()
            if rows:
                data["perf"] = rows
            if len(data) > n_base or clock.playing or "seek" in cmd or "speed" in cmd or "play" in cmd:
                send("turn", data)
            if clock.playing:
                w = time.perf_counter()
                time.sleep(max(0.001, frame - (w - t_turn)))
                ev.add("engine.sleep", time.perf_counter() - w, 0.0)
            else:
                time.sleep(0.02)
    finally:
        drift.stop()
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
