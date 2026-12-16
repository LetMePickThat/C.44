#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
JOURNAL -- the radar journal of a run in the loop (step 6.4-1 e, decision I7 of
Documentation/radar/Radar_in_the_loop_specification.md): <mission>.radar.npz next to the mission file, uncompressed, written
atomically; what the RADAR did and measured, never the truth (the association echo -> body is the world's scoring
file, sim/radar_run.py).

  meta            JSON: the run's information (mission, instant, plan signature, scenario name, duration, versions)
  look.*          one row per look (radar.loop.interface.Look): look_id, t_s, face, band, dir_ship (3), freq_ghz, pol,
                  waveform, hpbw_deg
  echo.*          one row per echo (radar.loop.interface.Echo): look_id, range_km, range_rate_mps, off_u_deg, off_v_deg,
                  rcs_dbsm, snr_db (NaN when not computed), path_loss_db
  det.*           one row per detection (radar.loop.outcome.Detection): look_id, t_s, face, band, range_km, range_rate_mps,
                  off_u_deg, off_v_deg, snr_db, echo_index (-1: a false alarm) (RMPv2 R1 f)
  op.*            one row per operator action applied (radar/loop/operator.py, MANUAL-ID / MANUAL-CHAR): t_s (its
                  instant), track, kind ("identity" or "class"), value ("" = the manual identity / class removed)
                  (version 8; version 7: t_s, track, identity, read as kind "identity"); version 9 (RTT-5a): the
                  ownship's live events too, kind "manoeuvre" or "attitude", track -1, value the event in JSON;
                  version 10 (RTT-5a3): kind "remove" too (an item of the run taken away)
The later steps (confirmations, tracks) add their own tables and raise JOURNAL_VERSION.
"""
from __future__ import annotations

import json
import os
from typing import List, Sequence

import numpy as np

from .interface import INTERFACE_VERSION, Echo, Look

JOURNAL_VERSION = 11             # 2 (RMPv2 R1 e): echo.path_loss_db; 3 (R1 f): det.*; 4 (gap E): det.job, conf.*,
#                                  the confirmation looks and their echoes with the others; 5 (gap F): trk.* (the
#                                  track events), the track update looks with the confirmation looks; 6: det.dir_meas
#                                  (the measured direction the plot shows, NaN when none; a version 5 journal is read
#                                  with none); 7 (MANUAL-ID, 14 December 2026): op.* (the operator's actions
#                                  applied; a version 5 or 6 journal is read with none); 8 (MANUAL-CHAR, 14 December
#                                  2026): op.kind and op.value in place of op.identity (the operator's
#                                  characterisation beside the classification; a version 7 journal's op.identity is
#                                  read as kind "identity"); 9 (RTT-5a, 15 December 2026): the ownship's live
#                                  events in op.* (value: the event in JSON, its text as long as needed); 10
#                                  (RTT-5a3, 15 December 2026): kind "remove" among them; 11 (DW-5d, 16 December
#                                  2026): meta.duration_s None for a scenario without an end date (meta.t_end_s the
#                                  instant the run reached)
_READ_VERSIONS = (5, 6, 7, 8, 9, 10, 11)
_LOOK_FIELDS = ("look_id", "t_s", "face", "band", "dir_ship", "freq_ghz", "pol", "waveform", "hpbw_deg")
_ECHO_FIELDS = ("look_id", "range_km", "range_rate_mps", "off_u_deg", "off_v_deg", "rcs_dbsm", "snr_db", "path_loss_db")


def radar_path(mission_path: str) -> str:
    """<mission>.radar.npz next to the mission file (I7)."""
    return f"{os.path.splitext(mission_path)[0]}.radar.npz"


_DET_FIELDS = ("look_id", "t_s", "face", "band", "range_km", "range_rate_mps", "off_u_deg", "off_v_deg", "snr_db",
               "echo_index", "job")
# gap E: the confirmations finished (radar/loop/confirm.py results)
_CONF_FIELDS = ("job", "sector", "face", "t_det_s", "t_end_s", "status", "latency_s", "required_s", "look_id",
                "false_alarm", "range_km", "stages")


# gap F: the track events (radar/loop/track.py TrackManager.events)
_TRK_FIELDS = ("t_s", "track", "event", "level", "mode", "why")
# MANUAL-ID / MANUAL-CHAR: the operator's actions applied (radar/loop/operator.py; version 7: t_s, track, identity)
_OP_FIELDS = ("t_s", "track", "kind", "value")


def write(path: str, meta: dict, looks: Sequence[Look], echoes: Sequence[Echo], detections: Sequence = (),
          confirm: Sequence[dict] = (), tracks: Sequence[dict] = (), operator: Sequence[dict] = ()) -> None:
    z = {"journal_version": np.array(JOURNAL_VERSION), "interface_version": np.array(INTERFACE_VERSION),
         "meta": np.array(json.dumps(meta, default=str, ensure_ascii=False))}
    z["look.look_id"] = np.array([lk.look_id for lk in looks], np.int64)
    z["look.t_s"] = np.array([lk.t_s for lk in looks], np.float64)
    z["look.face"] = np.array([lk.face for lk in looks], np.int8)
    z["look.band"] = np.array([lk.band for lk in looks], "U2")
    z["look.dir_ship"] = np.array([lk.dir_ship for lk in looks], np.float64).reshape(-1, 3)
    z["look.freq_ghz"] = np.array([lk.freq_ghz for lk in looks], np.float64)
    z["look.pol"] = np.array([lk.pol for lk in looks], "U1")
    z["look.waveform"] = np.array([lk.waveform for lk in looks], "U32")
    z["look.hpbw_deg"] = np.array([lk.hpbw_deg for lk in looks], np.float64)
    z["echo.look_id"] = np.array([e.look_id for e in echoes], np.int64)
    for name in _ECHO_FIELDS[1:]:
        z[f"echo.{name}"] = np.array([np.nan if getattr(e, name) is None else getattr(e, name) for e in echoes],
                                     np.float64)
    for name in _DET_FIELDS:
        vals = [getattr(d, name) for d in detections]
        dt = {"look_id": np.int64, "face": np.int8, "band": "U2", "echo_index": np.int64, "job": np.int64}.get(
            name, np.float64)
        z[f"det.{name}"] = np.array(vals, dt)
    z["det.dir_meas"] = np.array([(np.nan,) * 3 if d.dir_meas is None else d.dir_meas for d in detections],
                                 np.float64).reshape(-1, 3)
    for name in _CONF_FIELDS:
        dt = {"job": np.int64, "sector": "U32", "face": np.int8, "status": "U12", "look_id": np.int64,
              "false_alarm": np.bool_, "stages": np.int64}.get(name, np.float64)
        z[f"conf.{name}"] = np.array([c[name] for c in confirm], dt)
    for name in _TRK_FIELDS:
        dt = {"track": np.int64, "event": "U32", "level": np.int64, "mode": "U4", "why": "U48"}.get(name, np.float64)
        z[f"trk.{name}"] = np.array([e.get(name, "") if dt in ("U32", "U4", "U48") else e[name] for e in tracks], dt)
    z["op.t_s"] = np.array([float(e["t_s"]) for e in operator], np.float64)
    z["op.track"] = np.array([int(e["track"]) for e in operator], np.int64)
    z["op.kind"] = np.array([str(e.get("kind") or "identity") for e in operator], "U16")
    vals = [json.dumps(e["event"], sort_keys=True) if "event" in e else str(e.get("value", e.get("identity")) or "")
            for e in operator]
    z["op.value"] = np.array(vals, f"U{max([16] + [len(v) for v in vals])}")
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "wb") as fh:
        np.savez(fh, **z)
    os.replace(tmp, path)


def read(path: str) -> dict:
    """{"meta", "looks": [Look], "echoes": [Echo], ..., "operator": [action]}; ValueError for another journal or interface version."""
    with np.load(path, allow_pickle=False) as z:
        for key, want in (("journal_version", _READ_VERSIONS), ("interface_version", (INTERFACE_VERSION,))):
            got = int(z[key])
            if got not in want:
                raise ValueError(f"{path}: {key} {got}, this tool reads {', '.join(str(w) for w in want)}")
        meta = json.loads(str(z["meta"]))
        n = len(z["look.look_id"])
        looks: List[Look] = [Look(look_id=int(z["look.look_id"][k]), t_s=float(z["look.t_s"][k]),
                                  face=int(z["look.face"][k]), band=str(z["look.band"][k]),
                                  dir_ship=tuple(float(c) for c in z["look.dir_ship"][k]),
                                  freq_ghz=float(z["look.freq_ghz"][k]), pol=str(z["look.pol"][k]),
                                  waveform=str(z["look.waveform"][k]), hpbw_deg=float(z["look.hpbw_deg"][k]))
                             for k in range(n)]
        m = len(z["echo.look_id"])
        cols = {name: z[f"echo.{name}"] for name in _ECHO_FIELDS[1:]}
        echoes: List[Echo] = []
        for k in range(m):
            snr = float(cols["snr_db"][k])
            echoes.append(Echo(look_id=int(z["echo.look_id"][k]), range_km=float(cols["range_km"][k]),
                               range_rate_mps=float(cols["range_rate_mps"][k]), off_u_deg=float(cols["off_u_deg"][k]),
                               off_v_deg=float(cols["off_v_deg"][k]), rcs_dbsm=float(cols["rcs_dbsm"][k]),
                               snr_db=None if np.isnan(snr) else snr,
                               path_loss_db=float(cols["path_loss_db"][k])))
        from .outcome import Detection
        nd = len(z["det.look_id"])
        dm = z["det.dir_meas"] if "det.dir_meas" in z.files else np.full((nd, 3), np.nan)
        dets = [Detection(int(z["det.look_id"][k]), float(z["det.t_s"][k]), int(z["det.face"][k]),
                          str(z["det.band"][k]), float(z["det.range_km"][k]), float(z["det.range_rate_mps"][k]),
                          float(z["det.off_u_deg"][k]), float(z["det.off_v_deg"][k]), float(z["det.snr_db"][k]),
                          int(z["det.echo_index"][k]), int(z["det.job"][k]),
                          None if np.isnan(dm[k]).any() else tuple(float(c) for c in dm[k])) for k in range(nd)]
        nc = len(z["conf.job"])
        conf = [{name: z[f"conf.{name}"][k].item() for name in _CONF_FIELDS} for k in range(nc)]
        nt = len(z["trk.t_s"])
        trk = [{name: z[f"trk.{name}"][k].item() for name in _TRK_FIELDS} for k in range(nt)]
        if "op.kind" in z.files:                         # (versions 8 and 9; RTT-5a events: value in JSON)
            op = [{name: z[f"op.{name}"][k].item() for name in _OP_FIELDS} for k in range(len(z["op.t_s"]))]
        elif "op.t_s" in z.files:                        # (version 7: identities only)
            op = [{"t_s": z["op.t_s"][k].item(), "track": z["op.track"][k].item(), "kind": "identity",
                   "value": z["op.identity"][k].item()} for k in range(len(z["op.t_s"]))]
        else:                                            # (versions 5 and 6: none)
            op = []
    return {"meta": meta, "looks": looks, "echoes": echoes, "detections": dets, "confirm": conf, "tracks": trk,
            "operator": op}
