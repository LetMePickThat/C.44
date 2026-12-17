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
  dl.*            (version 12, data link D8, user 16 December 2026) one row per message of the ship's data link
                  (radar/loop/datalink.py MSG_FIELDS): t_s, track, kind ("state" / "drop"), t_est_s, frame, r_km (3),
                  v_kms (3), sigma_r_km, sigma_deg, identity, cls (a "drop": NaN and ""); a journal before version 12
                  is read with none; version 13 (user 16 December 2026): dl.merged_into (a "drop" of a merged
                  track: the kept track's number, else -1; read as -1 before version 13); version 16 (DL-SIGV, user
                  16 December 2026): dl.sigma_v_kms (km/s, 1-sigma per axis; read as NaN before version 16)
  ul.*            (version 14, uplink, user 16 December 2026) one row per message the friendly objects sent the ship
                  (radar/loop/datalink.py UL_FIELDS): t_s, sender (link number), kind ("state" / "drop"), frame, r_km (3),
                  v_kms (3), sigma_r_km, sigma_v_kms, identity (a "drop": NaN and ""); read with none before version 14;
                  version 15 (UL-LEVEL, user 16 December 2026): ul.level (-1: none; read without a level before 15);
                  version 17 (ORT-H, user 16 December 2026): ul.own (an own RV's message; read as absent before 17)
  rv.*            (version 18, the radar -> RV guidance feed, RV-0.1/RV-3, user 17 December 2026) one row per feed
                  message: the engaged tracks' "state" messages (same fields as a dl "state"): t_s, track, t_est_s,
                  frame, r_km (3), v_kms (3), sigma_r_km, sigma_deg, sigma_v_kms, identity, cls;
                  version 19 (RV-4, 17 December 2026): the "drop" messages (an engaged track's end: merged_into
                  the kept track, else -1; the state's fields NaN / "") and rv.kind ("state" / "drop"; a version
                  18 journal's rows are read as "state"); read with none before version 18
The later steps (confirmations, tracks) add their own tables and raise JOURNAL_VERSION.
"""
from __future__ import annotations

import json
import os
from typing import List, Sequence

import numpy as np

from .interface import INTERFACE_VERSION, Echo, Look

JOURNAL_VERSION = 19             # 2 (RMPv2 R1 e): echo.path_loss_db; 3 (R1 f): det.*; 4 (gap E): det.job, conf.*,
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
#                                  instant the run reached); 12 (data link, 16 December 2026): dl.* (the ship's
#                                  data link messages); 13 (16 December 2026): dl.merged_into; 14 (16 December
#                                  2026): ul.* (the uplink's messages); 15 (UL-LEVEL, user 16 December 2026): ul.level;
#                                  16 (DL-SIGV, user 16 December 2026): dl.sigma_v_kms; 17 (ORT-H, user 16
#                                  December 2026): ul.own; 18 (RV-0.1/RV-3, user 17 December 2026): rv.* (the radar
#                                  -> RV guidance feed's messages); 19 (RV-4, 17 December 2026): rv.kind and
#                                  rv.merged_into (the feed's "drop" messages; a version 18 journal reads as
#                                  kind "state")
_READ_VERSIONS = (5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19)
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
          confirm: Sequence[dict] = (), tracks: Sequence[dict] = (), operator: Sequence[dict] = (),
          datalink: Sequence[dict] = (), uplink: Sequence[dict] = (), rv_link: Sequence[dict] = ()) -> None:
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
    nan3 = (np.nan,) * 3
    z["dl.t_s"] = np.array([float(m["t_s"]) for m in datalink], np.float64)
    z["dl.track"] = np.array([int(m["track"]) for m in datalink], np.int64)
    z["dl.kind"] = np.array([str(m["kind"]) for m in datalink], "U8")
    z["dl.t_est_s"] = np.array([float(m.get("t_est_s", np.nan)) for m in datalink], np.float64)
    z["dl.frame"] = np.array([str(m.get("frame", "")) for m in datalink], "U16")
    z["dl.r_km"] = np.array([m.get("r_km", nan3) for m in datalink], np.float64).reshape(-1, 3)
    z["dl.v_kms"] = np.array([m.get("v_kms", nan3) for m in datalink], np.float64).reshape(-1, 3)
    z["dl.sigma_r_km"] = np.array([float(m.get("sigma_r_km", np.nan)) for m in datalink], np.float64)
    z["dl.sigma_deg"] = np.array([float(m.get("sigma_deg", np.nan)) for m in datalink], np.float64)
    z["dl.sigma_v_kms"] = np.array([float(m.get("sigma_v_kms", np.nan)) for m in datalink], np.float64)   # (v16)
    z["dl.identity"] = np.array([str(m.get("identity", "")) for m in datalink], "U16")
    z["dl.cls"] = np.array([str(m.get("cls", "")) for m in datalink], "U32")
    z["dl.merged_into"] = np.array([int(m.get("merged_into", -1)) for m in datalink], np.int64)
    z["ul.t_s"] = np.array([float(m["t_s"]) for m in uplink], np.float64)
    z["ul.sender"] = np.array([int(m["sender"]) for m in uplink], np.int64)
    z["ul.kind"] = np.array([str(m["kind"]) for m in uplink], "U8")
    z["ul.frame"] = np.array([str(m.get("frame", "")) for m in uplink], "U16")
    z["ul.r_km"] = np.array([m.get("r_km", nan3) for m in uplink], np.float64).reshape(-1, 3)
    z["ul.v_kms"] = np.array([m.get("v_kms", nan3) for m in uplink], np.float64).reshape(-1, 3)
    z["ul.sigma_r_km"] = np.array([float(m.get("sigma_r_km", np.nan)) for m in uplink], np.float64)
    z["ul.sigma_v_kms"] = np.array([float(m.get("sigma_v_kms", np.nan)) for m in uplink], np.float64)
    z["ul.identity"] = np.array([str(m.get("identity", "")) for m in uplink], "U16")
    z["ul.level"] = np.array([-1 if m.get("level") is None else int(m["level"]) for m in uplink], np.int64)   # (v15; -1: none)
    z["ul.own"] = np.array([bool(m.get("own", False)) for m in uplink], bool)                                 # (v17)
    z["rv.t_s"] = np.array([float(m["t_s"]) for m in rv_link], np.float64)                                    # (v18)
    z["rv.track"] = np.array([int(m["track"]) for m in rv_link], np.int64)
    z["rv.kind"] = np.array([str(m.get("kind", "state")) for m in rv_link], "U8")                            # (v19)
    z["rv.merged_into"] = np.array([int(m.get("merged_into", -1)) for m in rv_link], np.int64)               # (v19)
    z["rv.t_est_s"] = np.array([float(m.get("t_est_s", np.nan)) for m in rv_link], np.float64)
    z["rv.frame"] = np.array([str(m.get("frame", "")) for m in rv_link], "U16")
    z["rv.r_km"] = np.array([m.get("r_km", nan3) for m in rv_link], np.float64).reshape(-1, 3)
    z["rv.v_kms"] = np.array([m.get("v_kms", nan3) for m in rv_link], np.float64).reshape(-1, 3)
    z["rv.sigma_r_km"] = np.array([float(m.get("sigma_r_km", np.nan)) for m in rv_link], np.float64)
    z["rv.sigma_deg"] = np.array([float(m.get("sigma_deg", np.nan)) for m in rv_link], np.float64)
    z["rv.sigma_v_kms"] = np.array([float(m.get("sigma_v_kms", np.nan)) for m in rv_link], np.float64)
    z["rv.identity"] = np.array([str(m.get("identity", "")) for m in rv_link], "U16")
    z["rv.cls"] = np.array([str(m.get("cls", "")) for m in rv_link], "U32")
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
        dl = []                                          # (version 12: the data link; before: none)
        for k in range(len(z["dl.t_s"]) if "dl.t_s" in z.files else 0):
            m = {"t_s": float(z["dl.t_s"][k]), "track": int(z["dl.track"][k]), "kind": str(z["dl.kind"][k])}
            if m["kind"] == "drop":                      # (version 13: merged_into; before: -1)
                m["merged_into"] = int(z["dl.merged_into"][k]) if "dl.merged_into" in z.files else -1
            else:
                m.update(t_est_s=float(z["dl.t_est_s"][k]), frame=str(z["dl.frame"][k]),
                         r_km=[float(a) for a in z["dl.r_km"][k]], v_kms=[float(a) for a in z["dl.v_kms"][k]],
                         sigma_r_km=float(z["dl.sigma_r_km"][k]), sigma_deg=float(z["dl.sigma_deg"][k]),
                         identity=str(z["dl.identity"][k]), cls=str(z["dl.cls"][k]),
                         sigma_v_kms=(float(z["dl.sigma_v_kms"][k]) if "dl.sigma_v_kms" in z.files else float("nan")))
            dl.append(m)
        ul = []                                          # (version 14: the uplink; before: none)
        for k in range(len(z["ul.t_s"]) if "ul.t_s" in z.files else 0):
            m = {"t_s": float(z["ul.t_s"][k]), "sender": int(z["ul.sender"][k]), "kind": str(z["ul.kind"][k])}
            if m["kind"] == "state":
                m.update(frame=str(z["ul.frame"][k]), r_km=[float(a) for a in z["ul.r_km"][k]],
                         v_kms=[float(a) for a in z["ul.v_kms"][k]], sigma_r_km=float(z["ul.sigma_r_km"][k]),
                         sigma_v_kms=float(z["ul.sigma_v_kms"][k]), identity=str(z["ul.identity"][k]))
                if "ul.level" in z.files and int(z["ul.level"][k]) >= 0:     # (v15, UL-LEVEL)
                    m["level"] = int(z["ul.level"][k])
                if "ul.own" in z.files and bool(z["ul.own"][k]):              # (v17, ORT-H)
                    m["own"] = True
            ul.append(m)
        rv = []                                          # (version 18: the radar -> RV feed; before: none)
        for k in range(len(z["rv.t_s"]) if "rv.t_s" in z.files else 0):
            kind = str(z["rv.kind"][k]) if "rv.kind" in z.files else "state"       # (v19: the drops too)
            m = {"t_s": float(z["rv.t_s"][k]), "track": int(z["rv.track"][k]), "kind": kind,
                 "t_est_s": float(z["rv.t_est_s"][k]), "frame": str(z["rv.frame"][k]),
                 "r_km": [float(a) for a in z["rv.r_km"][k]],
                 "v_kms": [float(a) for a in z["rv.v_kms"][k]],
                 "sigma_r_km": float(z["rv.sigma_r_km"][k]), "sigma_deg": float(z["rv.sigma_deg"][k]),
                 "sigma_v_kms": float(z["rv.sigma_v_kms"][k]),
                 "identity": str(z["rv.identity"][k]), "cls": str(z["rv.cls"][k])}
            if kind == "drop":
                m["merged_into"] = int(z["rv.merged_into"][k]) if "rv.merged_into" in z.files else -1
            rv.append(m)
    return {"meta": meta, "looks": looks, "echoes": echoes, "detections": dets, "confirm": conf, "tracks": trk,
            "operator": op, "datalink": dl, "uplink": ul, "rv_link": rv}
