#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GEN_PARAM_TRACE -- traceability of the parameters (step 5.6, framed with the user on 29 November 2026).

Builds Documentation/Tracabilite_des_parametres.md from three sources, never by hand:
  - radar_system.toml: value, unit, status, source and date of every entry;
  - the readers recorded by the full test pass N3 (core/params.py, RADAR_PARAM_TRACE, in tests/.param_reads/): which
    module and function read each entry while the test missions were computed and the test suite ran;
  - the git history of radar_system.toml: every change of value or status of each entry, with its date and commit.
It also links each entry to the section of Documentation/Choix_architecturaux.md that describes it (sections 5 and 8).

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

from core import params as pm  # noqa: E402

DOC_OUT = os.path.join(ROOT, "Documentation", "Tracabilite_des_parametres.md")
CHOIX = os.path.join(ROOT, "Documentation", "Choix_architecturaux.md")
READS_DIR = os.path.join(ROOT, "tests", ".param_reads")
LAST_JSON = os.path.join(ROOT, "tests", ".param_trace_last.json")
TOML_REL = "radar_system.toml"


# ----------------------------------------------------------------------------- stamps
def status_stamp(params) -> str:
    """Hash of the statuses of the system entries (values_stamp covers the values only)."""
    st = {p.path: p.status for p in params if not p.path.startswith("tool.")}
    return hashlib.sha256(json.dumps(st, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def doc_stamps(text: str) -> Tuple[Optional[str], Optional[str]]:
    v = re.search(r"Empreinte des valeurs : `([0-9a-f]+)`", text)
    s = re.search(r"Empreinte des statuts : `([0-9a-f]+)`", text)
    return (v.group(1) if v else None, s.group(1) if s else None)


def is_current(params=None) -> bool:
    params = params if params is not None else pm.P
    if not os.path.exists(DOC_OUT):
        return False
    with open(DOC_OUT, encoding="utf-8") as fh:
        v, s = doc_stamps(fh.read())
    return v == pm.values_stamp(params) and s == status_stamp(params)


# ----------------------------------------------------------------------------- readers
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
                    out.setdefault(r["key"], set()).add((r["module"], r["function"]))
    return out, items


# ----------------------------------------------------------------------------- documentation sections
_HEAD = re.compile(r"^(#{3,4})\s+(?:(\d+\.\d+(?:\s+(?:bis|ter))?)\s+)?(.*)$")


def doc_rows(params=None) -> List[dict]:
    """Rows of the parameter tables of sections 5 and 8 of Choix_architecturaux.md: {key, section, cells, header}. The
    blocks of a heading are its backticked [names] (a #### heading inherits the number of its ### parent)."""
    params = params if params is not None else pm.P
    keys = {p.path for p in params}
    with open(CHOIX, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    rows, num, blocks, header, in_part = [], None, [], None, False
    for ln in lines:
        if ln.startswith("## "):
            in_part = ln.startswith("## 5.") or ln.startswith("## 8.")
            num, blocks, header = None, [], None
            continue
        if not in_part:
            continue
        m = _HEAD.match(ln)
        if m:
            if m.group(2):
                num = m.group(2).replace(" ", "\u00a0")
            blocks = re.findall(r"`\[([a-zA-Z0-9_.*]+)\]`", m.group(3))
            header = None
            continue
        if ln.startswith("|") and not ln.startswith("|---"):
            cells = [c.strip() for c in ln.strip().strip("|").split(" | ")]
            if header is None or not cells[0].startswith("`"):
                header = cells
                continue
            name = re.fullmatch(r"`([^`]+)`", cells[0])
            if not name:                               # an option row (`cfar_type` = "GO"), not the entry itself
                continue
            nm = name.group(1).strip("[]")
            cand = [f"{b}.{nm}" for b in blocks if "*" not in b] + [nm]
            for b in blocks:                          # [targets.*]: the row names the class or the key
                if "*" in b:
                    pre = b.split("*")[0]
                    cand += [k for k in keys if k.startswith(pre) and k.endswith("." + nm)]
            key = next((c for c in cand if c in keys), None)
            if key:
                rows.append({"key": key, "section": num or "", "cells": cells, "header": header})
        elif not ln.strip():
            header = None
    return rows


# ----------------------------------------------------------------------------- comparison of a documented value
_PREFIX = {"": 1.0, "%": 0.01, "µ": 1e-6, "u": 1e-6, "m": 1e-3, "k": 1e3, "M": 1e6, "G": 1e9, "n": 1e-9, "p": 1e-12}
_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")


def cell_numbers(text: str) -> List[float]:
    t = text.replace("\u202f", " ").replace("\u00a0", " ").replace("\u2009", " ").replace("−", "-").replace("–", "-")
    t = re.sub(r"(\d) (\d{3})(?!\d)", r"\1\2", t)                     # 4 900 -> 4900
    t = re.sub(r"(\d),(\d)", r"\1.\2", t)                              # 0,945 -> 0.945
    t = re.sub(r"(?<![\d.])(\d+)/(\d+)(?![\d.])", lambda m: repr(int(m.group(1)) / int(m.group(2))), t)   # 1/3
    t = re.sub(r"\s*[×x·]\s*10([⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+)", lambda m: "e" + m.group(1).translate(_SUP), t)
    t = re.sub(r"(?<![\d.])10([⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+)", lambda m: "1e" + m.group(1).translate(_SUP), t)
    return [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?(?:e-?\d+)?", t)]


def _flat(v) -> Optional[List[float]]:
    if isinstance(v, bool):
        return [1.0 if v else 0.0]
    if isinstance(v, (int, float)):
        return [float(v)]
    if isinstance(v, (list, tuple)):
        out = []
        for x in v:
            f = _flat(x)
            if f is None:
                return None
            out += f
        return out
    return None


def _close(a: float, b: float, rel: float = 1e-6) -> bool:
    return abs(a - b) <= rel * max(abs(a), abs(b), 1e-300)


def value_documented(cell: str, value) -> Optional[bool]:
    """True when the cell writes the value (any SI prefix or %, French decimals, lists, vrai / faux, strings); None
    when the cell gives no comparable figure (prose, a formula)."""
    low = cell.lower()
    if isinstance(value, bool):
        if "vrai" in low or "true" in low:
            return value is True
        if "faux" in low or "false" in low:
            return value is False
        return None
    if isinstance(value, str):
        norm = low.replace("−", "-").replace("–", "-")
        return value.lower() in norm if value else None
    fv = _flat(value)
    if fv is None:
        return None
    nums = cell_numbers(cell)
    if not nums:
        return None
    for scale in _PREFIX.values():
        sc = [n * scale for n in nums]
        if len(fv) == 1:
            if any(_close(x, fv[0]) for x in sc):
                return True
        else:                                          # a list: its values in order within the cell
            it = iter(sc)
            if all(any(_close(x, f) for x in it) for f in fv):
                return True
    return False


def documentation_mismatches(params=None) -> List[Tuple[str, str, str, str]]:
    """Rows of section 5 whose value or status differs from the file: (key, what, documented, file)."""
    params = params if params is not None else pm.P
    P = {p.path: p for p in params}
    out = []
    for r in doc_rows(params):
        if not r["section"].startswith("5"):
            continue
        h = [c.lower() for c in r["header"]]
        p = P[r["key"]]
        if "statut" in h:
            st = r["cells"][h.index("statut")] if h.index("statut") < len(r["cells"]) else ""
            st = st.strip("* ")
            if st in pm.STATUSES and st != p.status:
                out.append((r["key"], "statut", st, p.status))
        if "valeur" in h and h.index("valeur") < len(r["cells"]):
            cell = r["cells"][h.index("valeur")]
            if value_documented(cell, p.value) is False:
                out.append((r["key"], "valeur", cell, json.dumps(p.value, ensure_ascii=False)))
    return out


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
        return "vrai" if v else "faux"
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


def build(params=None) -> Tuple[str, dict]:
    params = params if params is not None else pm.P
    reads, items = readers()
    hist = history()
    sect: Dict[str, str] = {}
    for r in doc_rows(params):
        sect.setdefault(r["key"], r["section"])
    from core import radar_model as rm
    head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    system = [p for p in params if not p.path.startswith("tool.")]
    tool = [p for p in params if p.path.startswith("tool.")]
    counts = {s: sum(1 for p in system if p.status == s) for s in pm.STATUSES}
    unread = [p.path for p in system if p.path not in reads and p.path != "meta.file_version"]
    module_only = sum(1 for p in system if reads.get(p.path) and all(f == "<module>" for _m, f in reads[p.path]))
    L = ["# Traçabilité des paramètres", "",
         "Document **généré** par `tools/gen_param_trace.py` à la fin de chaque passe complète N3 (ne pas l'éditer à la "
         "main). Il donne, pour chaque paramètre du modèle et du simulateur de scénario, sa valeur, son unité, son "
         "statut, sa date et sa source tels qu'ils sont dans `radar_system.toml`, les modules et fonctions du code qui "
         "le lisent (relevés pendant le calcul des missions de test et la suite de tests du N3), la section de "
         "`Choix_architecturaux.md` qui le décrit, et l'historique de ses changements de valeur et de statut tiré de "
         "git. Les réglages de l'outil (`[tool.*]`) sont en annexe, avec leur valeur et leur unité seulement.", "",
         f"- Version du modèle : **V{rm.MODEL_VERSION}**",
         f"- Empreinte des valeurs : `{pm.values_stamp(params)}`",
         f"- Empreinte des statuts : `{status_stamp(params)}`",
         f"- Générée le {date.today().isoformat()}, sur le commit `{head}`",
         f"- Entrées : {len(system)} du modèle et du simulateur (V : {counts['V']}, D : {counts['D']}, "
         f"? : {counts['?']}), {len(tool)} réglages de l'outil",
         f"- Lectures relevées dans : {', '.join(items) if items else 'aucune collecte (lancer un N3)'}",
         f"- Paramètres lus seulement au chargement d'un module (constante de module) : {module_only}. Pour ceux-là, "
         "le lecteur indiqué est le module et non la fonction où la valeur agit.",
         f"- Paramètres sans lecteur relevé : {len(unread)}" + (f" ({', '.join(unread[:12])}"
                                                             f"{', ...' if len(unread) > 12 else ''})" if unread else ""),
         "", "La colonne « Lu par » écrit `module : fonction` ; `(chargement)` désigne une lecture au chargement du "
         "module. La colonne « Doc » renvoie à la section de `Choix_architecturaux.md`.", ""]
    blocks: Dict[str, List[pm.Param]] = {}
    for p in system:
        blocks.setdefault(_block(p.path), []).append(p)
    L.append("## Sommaire")
    L.append("")
    L += [f"- [`[{b}]`](#{re.sub(r'[^a-z0-9_-]', '', b.lower().replace('.', ''))}) ({len(v)})" for b, v in blocks.items()]
    L.append("- [Annexe : réglages de l'outil](#annexe--réglages-de-loutil)")
    L.append("")
    for b, ps in blocks.items():
        L += [f"## `[{b}]`", "", "| Paramètre | Valeur | Unité | Statut | Date | Lu par | Doc | Source |",
              "|---|---|---|---|---|---|---|---|"]
        for p in ps:
            rd = sorted(reads.get(p.path, set()))
            rtxt = "<br>".join(f"`{m}` : {'(chargement)' if f == '<module>' else f}" for m, f in rd) or "—"
            name = p.path[len(b) + 1:] if p.path.startswith(b + ".") else p.path
            L.append(f"| `{_cell(name)}` | {_cell(_fmt(p.value))} | {_cell(p.unit)} | {p.status} | {p.date} | {rtxt} | "
                     f"{sect.get(p.path, '—')} | {_cell(p.source)} |")
        ev = [(p.path, e) for p in ps for e in hist.get(p.path, []) if e["what"] != "ajout"]
        L.append("")
        if ev:
            L.append("Historique des changements de valeur et de statut :")
            L.append("")
            for k, e in sorted(ev, key=lambda x: (x[1]["date"], x[0])):
                nm = k[len(b) + 1:] if k.startswith(b + ".") else k
                what = (f"valeur {_fmt(e['old'])} → {_fmt(e['new'])}" if e["what"] == "valeur"
                        else f"statut {e['old']} → {e['new']}")
                L.append(f"- {e['date']} (`{e['commit']}`) `{_cell(nm)}` : {_cell(what)}")
        else:
            L.append("Aucun changement de valeur ni de statut depuis l'ajout des entrées.")
        L.append("")
    L += ["## Annexe : réglages de l'outil", "", "| Réglage | Valeur | Unité |", "|---|---|---|"]
    L += [f"| `{_cell(p.path)}` | {_cell(_fmt(p.value))} | {_cell(p.unit)} |" for p in tool]
    L.append("")
    summary = {"values": {p.path: p.value for p in system}, "status": {p.path: p.status for p in system},
               "readers": {k: sorted(f"{m}:{f}" for m, f in v) for k, v in reads.items() if not k.startswith("tool.")}}
    return "\n".join(L), summary


def diff_summary(old: Optional[dict], new: dict) -> str:
    if not old:
        return "traçabilité : première génération"
    ra = sum(len(set(new["readers"].get(k, [])) - set(old["readers"].get(k, []))) for k in new["readers"])
    rr = sum(len(set(old["readers"].get(k, [])) - set(new["readers"].get(k, []))) for k in old["readers"])
    vc = sum(1 for k, v in new["values"].items() if k in old["values"] and
             json.dumps(old["values"][k], sort_keys=True) != json.dumps(v, sort_keys=True))
    sc = sum(1 for k, s in new["status"].items() if k in old["status"] and old["status"][k] != s)
    nk = len(set(new["values"]) - set(old["values"]))
    gk = len(set(old["values"]) - set(new["values"]))
    parts = [f"{ra} lecteur(s) ajouté(s)", f"{rr} retiré(s)", f"{vc} valeur(s) changée(s)", f"{sc} statut(s) changé(s)"]
    if nk or gk:
        parts.append(f"{nk} entrée(s) ajoutée(s), {gk} supprimée(s)")
    return "traçabilité : " + (", ".join(parts) if (ra or rr or vc or sc or nk or gk) else "inchangée")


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
