#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GEN_PARAM_TRACE -- traceability of the parameters (step 5.6, framed with the user on 29 November 2026).

Builds Documentation/reference/Parameter_traceability.md from three sources, never by hand:
  - radar_system.toml: value, unit, status, source and date of every entry;
  - the readers recorded by the full test pass N3 (infra/params.py, RADAR_PARAM_TRACE, in tests/.param_reads/): which
    module and function read each entry while the test missions were computed and the test suite ran;
  - the git history of radar_system.toml: every change of value or status of each entry, with its date and commit.
It also names, for each entry, the section of the reference Documentation/reference/design/radar_design.tex that describes it.

Scope (user): the model and the scenario simulator (every entry outside [tool.*]) with readers, documentation and
history; the [tool.*] settings in an annex with their value and unit only.

  python tools/gen_param_trace.py            write the document (and tests/.param_trace_last.json, local)
  python tools/gen_param_trace.py --check    exit 1 if the document is not current (values, statuses)

The N3 runs it at its end when the collection of the readers is complete, and prints the summary of the changes.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tomllib
from datetime import date
from typing import Dict, List, Optional, Set, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # app/
sys.path.insert(0, ROOT)

from infra import params as pm  # noqa: E402

DOC_OUT = os.path.join(ROOT, "Documentation", "reference", "Parameter_traceability.md")
READS_DIR = os.path.join(ROOT, "tests", ".param_reads")
# Readers the N3 cannot record: the user interface only (no test mission or test opens a window). Kept by hand.
UI_READERS = {
    "ownship.name": {("ui/common/simview/texts.py", "shown_ship_name")},
    "ownship.code": {("ui/common/track_names.py", "<module>")},
}
LAST_JSON = os.path.join(ROOT, "tests", ".param_trace_last.json")
TOML_REL = "radar_system.toml"


# ----------------------------------------------------------------------------- stamps
def status_stamp(params) -> str:
    """Hash of the statuses of the system entries (values_stamp covers the values only)."""
    st = {p.path: p.status for p in params if not p.path.startswith("tool.")}
    return hashlib.sha256(json.dumps(st, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def doc_stamps(text: str) -> Tuple[Optional[str], Optional[str]]:
    v = re.search(r"(?:Stamp of the values: |Empreinte des valeurs : )`([0-9a-f]+)`", text)
    s = re.search(r"(?:Stamp of the statuses: |Empreinte des statuts : )`([0-9a-f]+)`", text)
    return (v.group(1) if v else None, s.group(1) if s else None)


def is_current(params=None) -> bool:
    params = params if params is not None else pm.P
    if not os.path.exists(DOC_OUT):
        return False
    with open(DOC_OUT, encoding="utf-8") as fh:
        v, s = doc_stamps(fh.read())
    return v == pm.values_stamp(params) and s == status_stamp(params)


# ----------------------------------------------------------------------------- readers
def _current_path(module: str) -> str:
    """A reader recorded before R-1 (the files by segment, 13 December 2026) under its former path: its path now."""
    from infra import legacy
    if not module.endswith(".py"):
        return module
    new = legacy.new_name(module[:-3].replace("/", "."))
    return new.replace(".", "/") + ".py" if new else module


def readers() -> Tuple[Dict[str, Set[Tuple[str, str]]], List[str]]:
    """{key: {(module, function)}} from every trace file, the readers in tests/ left out (a test reading a value is not
    a use of it); and the sub-directories found (the items of the N3)."""
    out: Dict[str, Set[Tuple[str, str]]] = {}
    items: List[str] = []
    if not os.path.isdir(READS_DIR):
        return out, items
    for d in sorted(os.listdir(READS_DIR)):
        full = os.path.join(READS_DIR, d)
        if not os.path.isdir(full):
            continue
        items.append(d)
        for f in os.listdir(full):
            if not f.endswith(".jsonl"):
                continue
            with open(os.path.join(full, f), encoding="utf-8") as fh:
                for line in fh:
                    try:
                        r = json.loads(line)
                    except ValueError:
                        continue                      # a line cut by a process killed while writing
                    if r["module"].startswith("tests/"):
                        continue
                    out.setdefault(r["key"], set()).add((_current_path(r["module"]), r["function"]))
    for k, v in UI_READERS.items():
        out.setdefault(k, set()).update(v)
    return out, items


# ----------------------------------------------------------------------------- git history
def history() -> Dict[str, List[dict]]:
    """{key: [{date, commit, what, old, new}]} oldest first: every change of value or status of an entry over the
    commits that touched radar_system.toml (renames followed), and the commit where the entry appeared."""
    try:
        log = subprocess.run(["git", "log", "--follow", "--name-only", "--format=@@%h|%ad", "--date=short",
                              "--", TOML_REL], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return {}
    commits, cur = [], None
    for ln in log.splitlines():
        if ln.startswith("@@"):
            h, d = ln[2:].split("|")
            cur = {"commit": h, "date": d, "path": None}
            commits.append(cur)
        elif ln.strip() and cur is not None and cur["path"] is None:
            cur["path"] = ln.strip()
    commits.reverse()                                  # oldest first (git cannot combine --follow and --reverse)
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    prev: Dict[str, Tuple[object, str]] = {}
    out: Dict[str, List[dict]] = {}
    for c in commits:
        if not c["path"]:
            continue
        try:
            raw = subprocess.run(["git", "show", f"{c['commit']}:{c['path']}"], cwd=top or ROOT, capture_output=True,
                                 check=True).stdout
            data = tomllib.loads(raw.decode("utf-8"))
        except (subprocess.CalledProcessError, tomllib.TOMLDecodeError, UnicodeDecodeError):
            continue
        ents: Dict[str, pm.Param] = {}
        try:
            pm._walk(data, "", c["path"], ents)
        except pm.ParamError:
            continue                                   # a version of the file in an older format
        now = {k: (e.value, e.status) for k, e in ents.items() if not k.startswith("tool.")}
        for k, (v, s) in now.items():
            if k not in prev:
                out.setdefault(k, []).append({"date": c["date"], "commit": c["commit"], "what": "ajout",
                                              "old": None, "new": v, "status": s})
                continue
            pv, ps = prev[k]
            if json.dumps(pv, sort_keys=True) != json.dumps(v, sort_keys=True):
                out.setdefault(k, []).append({"date": c["date"], "commit": c["commit"], "what": "valeur",
                                              "old": pv, "new": v, "status": s})
            elif ps != s:
                out.setdefault(k, []).append({"date": c["date"], "commit": c["commit"], "what": "statut",
                                              "old": ps, "new": s, "status": s})
        prev = now
    return out


# ----------------------------------------------------------------------------- document
def _fmt(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return f"{v:g}"
    if isinstance(v, str):
        return f"\"{v}\""
    return json.dumps(v, ensure_ascii=False)


def _cell(t: str) -> str:
    return str(t).replace("|", "\\|").replace("\n", " ")


def _block(key: str) -> str:
    parts = key.split(".")
    if parts[0] in ("band", "targets", "jammers", "sky") and len(parts) > 2:
        return ".".join(parts[:2]) if not (parts[0] == "band" and len(parts) > 3) else ".".join(parts[:3])
    return ".".join(parts[:-1]) if len(parts) > 1 else parts[0]


# Section of the single reference (Documentation/reference/design/radar_design.tex) that describes each block of the file:
# the longest matching prefix wins (user, 29 November 2026: the reference replaces section 5 of the former journal).
REFERENCE_SECTIONS = {
    "meta": "—",
    "geometry": "The radar: faces and geometry",
    "aperture": "Antenna model",
    "search_grid": "Detection criterion; Search optimiser",
    "detection": "Detection criterion",
    "processing": "Signal processing",
    "power": "Transmit chain and power budget",
    "migration": "Signal processing",
    "multibeam": "Waveforms: transmit multibeam",
    "coherence": "Signal processing",
    "estimation": "Antenna model (angle accuracy)",
    "waveform": "Waveforms",
    "thermal": "Transmit chain and power budget: thermal budget",
    "scheduler": "Scheduler",
    "repointing": "Re-pointing in flight",
    "compute": "Compute and data",
    "band": "The radar: bands and roles; Band model",
    "band.S.rx": "Receive chain",
    "band.Ku.rx": "Receive chain",
    "band.S.tx": "Transmit chain and power budget",
    "band.Ku.tx": "Transmit chain and power budget",
    "band.S.losses_db": "Radar equation and loss budget",
    "band.Ku.losses_db": "Radar equation and loss budget",
    "band.S.errors": "Other functions: array errors and calibration",
    "band.Ku.errors": "Other functions: array errors and calibration",
    "sky": "Receive chain: sky noise",
    "sky.surface": "Environment: surfaces",
    "jamming": "Environment: jammers",
    "jammers": "Environment: jammers",
    "isolation": "Receive chain: isolation between bands and faces",
    "targets": "Target models",
    "confirmation": "Confirmation and active tracking in Ku",
    "tracking": "Confirmation and active tracking in Ku",
    "ship": "The radar: faces and geometry; Environment: spacecraft structure",
    "sim": "The tool and its place in the project (scenario simulator)",
}


def reference_section(key: str) -> str:
    parts = key.split(".")
    for n in range(len(parts), 0, -1):
        pre = ".".join(parts[:n])
        if pre in REFERENCE_SECTIONS:
            return REFERENCE_SECTIONS[pre]
    return "—"


def build(params=None) -> Tuple[str, dict]:
    params = params if params is not None else pm.P
    reads, items = readers()
    hist = history()
    from radar.rf import radar_model as rm
    head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    system = [p for p in params if not p.path.startswith("tool.")]
    tool = [p for p in params if p.path.startswith("tool.")]
    counts = {s: sum(1 for p in system if p.status == s) for s in pm.STATUSES}
    unread = [p.path for p in system if p.path not in reads and p.path != "meta.file_version"]
    module_only = sum(1 for p in system if reads.get(p.path) and all(f == "<module>" for _m, f in reads[p.path]))
    L = ["# Parameter traceability", "",
         "This document is **generated** by `tools/gen_param_trace.py` at the end of every full test pass N3; do not "
         "edit it by hand. For every parameter of the model and of the scenario simulator it gives the value, unit, "
         "status, date and source written in `radar_system.toml`, the modules and functions of the code that read it "
         "(recorded while the N3 computes the test missions and runs the test suite), the section of the reference "
         "`Documentation/reference/design/radar_design.tex` that describes it, and the history of its changes of value and of "
         "status taken from git. The settings of the tool (`[tool.*]`) are listed in an annex with their value and "
         "unit only.", "",
         f"- Model version: **V{rm.MODEL_VERSION}**",
         f"- Stamp of the values: `{pm.values_stamp(params)}`",
         f"- Stamp of the statuses: `{status_stamp(params)}`",
         f"- Generated on {date.today().isoformat()}, at commit `{head}`",
         f"- Entries: {len(system)} of the model and the simulator (V: {counts['V']}, D: {counts['D']}, "
         f"?: {counts['?']}), {len(tool)} settings of the tool",
         f"- Readers recorded in: {', '.join(items) if items else 'no collection yet (run an N3)'}",
         f"- Parameters read only when a module is loaded (a module constant): {module_only}. For those, the reader "
         "given is the module, not the function in which the value acts.",
         f"- Parameters with no reader recorded: {len(unread)}" + (f" ({', '.join(unread[:12])}"
                                                                 f"{', ...' if len(unread) > 12 else ''})" if unread else ""),
         "", "The column \"Read by\" writes `module`: function, and \"(module load)\" marks a read when the module is "
         "loaded. The column \"Reference\" names the section of the reference that describes the parameter.", ""]
    blocks: Dict[str, List[pm.Param]] = {}
    for p in system:
        blocks.setdefault(_block(p.path), []).append(p)
    L.append("## Contents")
    L.append("")
    L += [f"- [`[{b}]`](#{re.sub(r'[^a-z0-9_-]', '', b.lower().replace('.', ''))}) ({len(v)})" for b, v in blocks.items()]
    L.append("- [Annex: settings of the tool](#annex-settings-of-the-tool)")
    L.append("")
    for b, ps in blocks.items():
        L += [f"## `[{b}]`", "", "| Parameter | Value | Unit | Status | Date | Read by | Reference | Source |",
              "|---|---|---|---|---|---|---|---|"]
        for p in ps:
            rd = sorted(reads.get(p.path, set()))
            rtxt = "<br>".join(f"`{m}`: {'(module load)' if f == '<module>' else f}" for m, f in rd) or "—"
            name = p.path[len(b) + 1:] if p.path.startswith(b + ".") else p.path
            L.append(f"| `{_cell(name)}` | {_cell(_fmt(p.value))} | {_cell(p.unit)} | {p.status} | {p.date} | {rtxt} | "
                     f"{reference_section(p.path)} | {_cell(p.source)} |")
        ev = [(p.path, e) for p in ps for e in hist.get(p.path, []) if e["what"] != "ajout"]
        L.append("")
        if ev:
            L.append("Changes of value and of status:")
            L.append("")
            for k, e in sorted(ev, key=lambda x: (x[1]["date"], x[0])):
                nm = k[len(b) + 1:] if k.startswith(b + ".") else k
                what = (f"value {_fmt(e['old'])} → {_fmt(e['new'])}" if e["what"] == "valeur"
                        else f"status {e['old']} → {e['new']}")
                L.append(f"- {e['date']} (`{e['commit']}`) `{_cell(nm)}`: {_cell(what)}")
        else:
            L.append("No change of value or of status since the entries were added.")
        L.append("")
    L += ["## Annex: settings of the tool", "", "| Setting | Value | Unit |", "|---|---|---|"]
    L += [f"| `{_cell(p.path)}` | {_cell(_fmt(p.value))} | {_cell(p.unit)} |" for p in tool]
    L.append("")
    summary = {"values": {p.path: p.value for p in system}, "status": {p.path: p.status for p in system},
               "readers": {k: sorted(f"{m}:{f}" for m, f in v) for k, v in reads.items() if not k.startswith("tool.")}}
    return "\n".join(L), summary


def diff_summary(old: Optional[dict], new: dict) -> str:
    if not old:
        return "traceability: first generation"
    ra = sum(len(set(new["readers"].get(k, [])) - set(old["readers"].get(k, []))) for k in new["readers"])
    rr = sum(len(set(old["readers"].get(k, [])) - set(new["readers"].get(k, []))) for k in old["readers"])
    vc = sum(1 for k, v in new["values"].items() if k in old["values"] and
             json.dumps(old["values"][k], sort_keys=True) != json.dumps(v, sort_keys=True))
    sc = sum(1 for k, s in new["status"].items() if k in old["status"] and old["status"][k] != s)
    nk = len(set(new["values"]) - set(old["values"]))
    gk = len(set(old["values"]) - set(new["values"]))
    parts = [f"{ra} reader(s) added", f"{rr} removed", f"{vc} value(s) changed", f"{sc} status(es) changed"]
    if nk or gk:
        parts.append(f"{nk} entr(y/ies) added, {gk} removed")
    return "traceability: " + (", ".join(parts) if (ra or rr or vc or sc or nk or gk) else "unchanged")


def main(argv) -> int:
    if "--check" in argv:
        ok = is_current()
        print("traceability document current" if ok else "traceability document NOT current: python tools/gen_param_trace.py")
        return 0 if ok else 1
    text, summ = build()
    old = None
    if os.path.exists(LAST_JSON):
        try:
            with open(LAST_JSON, encoding="utf-8") as fh:
                old = json.load(fh)
        except (OSError, ValueError):
            old = None
    with open(DOC_OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    with open(LAST_JSON, "w", encoding="utf-8") as fh:
        json.dump(summ, fh, default=str)
    print(f"written {os.path.relpath(DOC_OUT, ROOT)}")
    print(diff_summary(old, summ))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
