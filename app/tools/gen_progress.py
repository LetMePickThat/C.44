"""Progress page of the path to the MVP (user, 9 December 2026): reads Documentation/MVP_progress.toml (the single
source, edited at every step) and writes Documentation/Progress.html, one standalone file (no network, no library),
light and dark; a model version per task (the version the step brought, or the one in force: "tool" = no
model change). Run from app/:  python tools/gen_progress.py"""
import datetime
import html
import os
import subprocess
import sys
import tomllib

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(HERE, "Documentation", "MVP_progress.toml")
OUT = os.path.join(HERE, "Documentation", "Progress.html")

STATES = {   # state: (label, icon, css class); the status colour never alone: icon + label
    "done": ("Done", "✔", "s-done"),
    "doing": ("In progress", "◐", "s-doing"),
    "user": ("Waiting for the user", "⏸", "s-user"),
    "todo": ("To do", "○", "s-todo"),
    "blocked": ("Blocked", "✖", "s-blocked"),
}
OWNERS = {"user": "User", "claude": "Claude", "both": "Both"}

CSS = """
:root{--surface:#ffffff;--surface-2:#f6f6f6;--text:#191919;--text-2:#666666;--grid:#e7e7e7;--axis:#c2c2c2;
--fill:#257de0;--good:#0aac23;--warn:#fbb315;--crit:#dc3c3d;--ring:rgba(11,11,11,0.10)}
@media (prefers-color-scheme:dark){:root{--surface:#191919;--surface-2:#222222;--text:#efefef;--text-2:#9c9c9c;
--grid:#303030;--axis:#474747;--fill:#338ced;--ring:rgba(255,255,255,0.10)}}
*{box-sizing:border-box}
body{margin:0;background:var(--surface);color:var(--text);font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif;
font-variant-numeric:tabular-nums}
main{max-width:1100px;margin:0 auto;padding:24px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:17px;margin:28px 0 8px}
.sub{color:var(--text-2);margin:0 0 20px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}
.tile{background:var(--surface-2);border:1px solid var(--ring);border-radius:8px;padding:14px}
.tile .k{color:var(--text-2);font-size:12px;text-transform:uppercase;letter-spacing:.04em}
.tile .v{font-size:30px;font-weight:600;margin:2px 0}
.tile ul{margin:6px 0 0;padding-left:18px}
.meter{height:8px;background:var(--grid);border-radius:4px;overflow:hidden;margin-top:6px}
.meter>span{display:block;height:100%;background:var(--fill);border-radius:4px}
.phase{border:1px solid var(--ring);border-radius:8px;margin:12px 0;overflow:hidden}
.phase>summary{list-style:none;cursor:pointer}.phase>summary::-webkit-details-marker{display:none}
.phase>summary .t::before{content:"▸  ";color:var(--text-2)}.phase[open]>summary .t::before{content:"▾  "}
.phase>summary{display:flex;gap:16px;align-items:center;padding:10px 14px;background:var(--surface-2)}
h3{font-size:15px;margin:22px 0 6px;color:var(--text-2);text-transform:uppercase;letter-spacing:.05em}
.phase>summary .t{flex:1;font-weight:600}.phase>summary .n{color:var(--text-2);white-space:nowrap}
.phase>summary .meter{width:180px;margin:0}
table{width:100%;border-collapse:collapse}
th,td{text-align:left;padding:6px 14px;border-top:1px solid var(--grid);vertical-align:top}
th{color:var(--text-2);font-weight:500;font-size:12px}
td.id{white-space:nowrap;font-weight:600}td.dt,td.ow{white-space:nowrap;color:var(--text-2)}
.st{white-space:nowrap}
.st i{font-style:normal;display:inline-block;width:1.4em;text-align:center;font-weight:700}
.s-done i{color:var(--good)}.s-doing i{color:var(--fill)}.s-user i{color:#b07a00}.s-todo i{color:var(--axis)}
.s-blocked i{color:var(--crit)}
@media (prefers-color-scheme:dark){.s-user i{color:var(--warn)}}
tr.cur td{background:color-mix(in srgb,var(--fill) 10%,transparent)}
.note{color:var(--text-2);font-size:12px}
.filters{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}
.filters button{font:inherit;padding:4px 10px;border-radius:6px;border:1px solid var(--axis);background:var(--surface);
color:var(--text);cursor:pointer}.filters button[aria-pressed=true]{border-color:var(--fill);font-weight:600}
footer{color:var(--text-2);font-size:12px;margin-top:28px}
"""

JS = """
const bs=document.querySelectorAll('.filters button');
bs.forEach(b=>b.addEventListener('click',()=>{bs.forEach(x=>x.setAttribute('aria-pressed',x===b));
const f=b.dataset.f;if(f!=='all')document.querySelectorAll('details.phase').forEach(d=>d.open=true);
document.querySelectorAll('tr[data-s]').forEach(r=>{r.hidden=!(f==='all'||r.dataset.s===f||
(f==='open'&&r.dataset.s!=='done'))});}));
"""


def _e(x) -> str:
    return html.escape(str(x))


def _commit() -> str:
    try:
        return subprocess.run(["git", "log", "-1", "--format=%h"], cwd=HERE, capture_output=True, text=True,
                              timeout=10).stdout.strip()
    except Exception:  # noqa: BLE001 -- no git: the page without it
        return ""


def build(data: dict) -> str:
    phases = data["phase"]
    every = [(p, t) for p in phases for t in p["tasks"]]
    for _, t in every:
        if t["state"] not in STATES:
            raise SystemExit(f"{t['id']}: unknown state {t['state']!r} (one of {', '.join(STATES)})")
    n = len(every)
    n_done = sum(t["state"] == "done" for _, t in every)
    mvp = [(p, t) for p, t in every if p.get("group", "mvp") == "mvp"]
    n_mvp, d_mvp = len(mvp), sum(t["state"] == "done" for _, t in mvp)
    cur = next(((p, t) for p, t in mvp if t["state"] != "done"), None)
    waiting = [(p, t) for p, t in every if t["state"] == "user"]
    nxt = [(p, t) for p, t in mvp if t["state"] in ("todo", "doing") and (cur is None or t is not cur[1])][:4]
    pct = 100.0 * n_done / n if n else 100.0
    pct_mvp = 100.0 * d_mvp / n_mvp if n_mvp else 100.0
    m = data.get("meta", {})
    out = ["<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>",
           "<meta name='viewport' content='width=device-width,initial-scale=1'>",
           f"<title>{_e(m.get('title', 'Progress'))}</title><style>{CSS}</style></head><body><main>",
           f"<h1>{_e(m.get('title', 'Progress'))}</h1>",
           f"<p class='sub'>MVP: {_e(m.get('mvp', ''))}</p>", "<div class='tiles'>",
           f"<div class='tile'><div class='k'>Path to the MVP</div><div class='v'>{pct_mvp:.0f} %</div>"
           f"<div>{d_mvp} of {n_mvp} tasks</div><div class='meter' role='img' aria-label='{d_mvp} of {n_mvp} MVP "
           f"tasks done'><span style='width:{pct_mvp:.1f}%'></span></div>"
           f"<div class='k' style='margin-top:12px'>Whole project</div><div>{n_done} of {n} tasks, {pct:.0f} %</div>"
           f"<div class='meter' role='img' aria-label='{n_done} of {n} tasks done'><span style='width:{pct:.1f}%'>"
           f"</span></div></div>"]
    if cur:
        p, t = cur
        lab = STATES[t["state"]][0]
        out.append(f"<div class='tile'><div class='k'>Where we are</div><div class='v' style='font-size:20px'>"
                   f"{_e(t['id'])}</div><div>{_e(t['title'])}</div><div class='note'>{_e(p['id'])} &middot; "
                   f"{_e(lab)}</div></div>")
    out.append("<div class='tile'><div class='k'>Waiting for the user</div>" +
               ("<ul>" + "".join(f"<li><b>{_e(t['id'])}</b> {_e(t['title'])}</li>" for _, t in waiting) + "</ul>"
                if waiting else "<div class='note'>nothing</div>") + "</div>")
    out.append("<div class='tile'><div class='k'>Next</div><ul>" +
               "".join(f"<li><b>{_e(t['id'])}</b> {_e(t['title'])} <span class='note'>"
                       f"({_e(OWNERS.get(t.get('owner'), ''))})</span></li>" for _, t in nxt) + "</ul></div></div>")
    out.append("<h2>Phases</h2><div class='filters' role='group' aria-label='Filter the tasks'>"
               "<button data-f='all' aria-pressed='true'>All</button><button data-f='open' aria-pressed='false'>Open"
               "</button>" + "".join(f"<button data-f='{k}' aria-pressed='false'>{v[1]} {_e(v[0])}</button>"
                                     for k, v in STATES.items()) + "</div>")
    groups = {"pre": "Preliminary work (December 2025 - October 2026, other folders of Documents/TLW)",
              "history": "Since the start of the project", "mvp": "Path to the MVP", "after": "After the MVP"}
    shown = None
    for p in phases:
        g = p.get("group", "mvp")
        if g != shown:
            out.append(f"<h3>{_e(groups.get(g, g))}</h3>")
            shown = g
        ts = p["tasks"]
        d = sum(t["state"] == "done" for t in ts)
        pp = 100.0 * d / len(ts) if ts else 100.0
        opened = "" if (ts and d == len(ts)) else " open"
        out.append(f"<details class='phase'{opened}><summary><span class='t'>{_e(p['title'])}</span>"
                   f"<span class='n'>{d} / {len(ts)}</span><div class='meter' role='img' aria-label='{d} of "
                   f"{len(ts)} done'><span style='width:{pp:.1f}%'></span></div></summary>")
        out.append("<table><thead><tr><th>Task</th><th>Version</th><th>Content</th><th>State</th><th>Who</th><th>Date</th>"
                   "<th>Ref</th></tr></thead><tbody>")
        for t in ts:
            lab, ico, cls = STATES[t["state"]]
            iscur = cur is not None and t is cur[1]
            note = f"<div class='note'>{_e(t['note'])}</div>" if t.get("note") else ""
            out.append(f"<tr data-s='{t['state']}'{' class=cur' if iscur else ''}><td class='id'>{_e(t['id'])}"
                       f"</td><td class='dt'>{_e(t.get('version', ''))}</td><td>{_e(t['title'])}{note}</td><td class='st {cls}'><i aria-hidden='true'>{ico}</i>"
                       f"{_e(lab)}</td><td class='ow'>{_e(OWNERS.get(t.get('owner'), ''))}</td><td class='dt'>"
                       f"{_e(t.get('date', ''))}</td><td class='dt'>{_e(t.get('ref', ''))}</td></tr>")
        out.append(f"</tbody></table><div class='note' style='padding:6px 14px'>Detail: {_e(p.get('spec', ''))}"
                   f"</div></details>")
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    out.append(f"<footer>Generated {stamp} from Documentation/MVP_progress.toml (source updated "
               f"{_e(m.get('updated', ''))}, commit {_e(_commit())}) by tools/gen_progress.py.</footer>")
    out.append(f"</main><script>{JS}</script></body></html>")
    return "\n".join(out)


def main() -> int:
    with open(SRC, "rb") as fh:
        data = tomllib.load(fh)
    page = build(data)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(page)
    every = [(p, t) for p in data["phase"] for t in p["tasks"]]
    done = sum(t["state"] == "done" for _, t in every)
    mvp = [t for p, t in every if p.get("group", "mvp") == "mvp"]
    print(f"{OUT}: {done} / {len(every)} tasks done, path to the MVP {sum(t['state'] == 'done' for t in mvp)} / "
          f"{len(mvp)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
