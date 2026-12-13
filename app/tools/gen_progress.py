"""Progress page of the path to the MVP (user, 9 December 2026): reads Documentation/MVP_progress.toml (the single
source, edited at every step) and writes Documentation/Progress.html, one standalone file (no network, no library),
light and dark; a timeline by domain (lanes, links between the tasks: user, 10
December 2026) above the detail by phase; a model version per task (the version the step brought, or the one in force: "tool" = no
model change). Run from app/:  python tools/gen_progress.py"""
import datetime
import html
import json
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
    "dropped": ("Dropped", "⊘", "s-dropped"),     # (user, 13 December 2026: Radar Suite dropped)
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
.s-blocked i{color:var(--crit)}.s-dropped i{color:var(--text-2)}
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

DOMAINS = [   # lanes of the timeline, top to bottom (user, 10 December 2026)
    ("found", "Foundations / tooling"),
    ("rf", "RF / physics"),
    ("radar", "Radar functions"),
    ("cms", "CMS (combat management)"),        # (user, 13 December 2026)
    ("plan", "Planning (Pmiss)"),
    ("sim", "Scenario / simulation"),
    ("rt", "Real-time engine (RMPv2)"),
    ("valid", "Validation / fidelity"),
    ("gui", "GUI"),
]
PILL_W, PILL_H, ROW_H, COL_W, STACK, LANE_PAD, AXIS_H, BREAK_W, GAP_DAYS = 96, 22, 28, 106, 4, 6, 44, 46, 30
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

TL_CSS = """
.bleed{margin-left:calc(50% - 50vw + 16px);margin-right:calc(50% - 50vw + 16px)}
body{overflow-x:hidden}
.tlwrap{display:flex;border:1px solid var(--ring);border-radius:8px;overflow:hidden;margin-top:8px}
.tllanes{flex:none;width:170px;background:var(--surface-2);border-right:1px solid var(--grid)}
.tllanes div{display:flex;align-items:center;padding:0 10px;font-weight:600;font-size:12px;border-top:1px solid var(--grid)}
.tlscroll{overflow-x:auto;flex:1}
.tlscroll svg{display:block}
svg text{fill:var(--text);font:11px system-ui,-apple-system,"Segoe UI",sans-serif}
svg .ax{fill:var(--text-2)}svg .axl{stroke:var(--grid)}
svg .lane{fill:var(--surface)}svg .lane.alt{fill:var(--surface-2)}
svg .brk{fill:none;stroke:var(--axis);stroke-dasharray:3 3}
svg .today{stroke:var(--crit);stroke-width:1.5;stroke-dasharray:5 3}svg .todayt{fill:var(--crit);font-weight:600}
svg .lk{fill:none;stroke:var(--axis);stroke-width:1}svg .lk.x{stroke:var(--text-2);stroke-width:1.6}
svg .tk{cursor:pointer}svg .tk rect{stroke:var(--axis);stroke-width:1}
svg .tk.s-done rect{fill:color-mix(in srgb,var(--good) 18%,var(--surface));stroke:var(--good)}
svg .tk.s-doing rect{fill:color-mix(in srgb,var(--fill) 22%,var(--surface));stroke:var(--fill)}
svg .tk.s-user rect{fill:color-mix(in srgb,var(--warn) 35%,var(--surface));stroke:#b07a00}
svg .tk.s-todo rect{fill:var(--surface);stroke-dasharray:3 2}
svg .tk.s-blocked rect{fill:color-mix(in srgb,var(--crit) 22%,var(--surface));stroke:var(--crit)}
svg .tk.s-dropped rect{fill:var(--surface-2);stroke:var(--axis);stroke-dasharray:1 2}
svg .tk.cur rect{stroke:var(--text);stroke-width:2.5}
svg .tk.sel rect{stroke:var(--text);stroke-width:2.5}
svg .dim,svg .fo{opacity:.15}svg .lk.on{stroke:var(--fill);stroke-width:2;opacity:1}
.info{min-height:64px;background:var(--surface-2);border:1px solid var(--ring);border-radius:8px;padding:10px 14px;margin-top:8px}
.legend{display:flex;gap:16px;flex-wrap:wrap;color:var(--text-2);font-size:12px;margin:6px 0}
.legend svg{vertical-align:middle}
"""

TL_JS = """
const TL=JSON.parse(document.getElementById('tldata').textContent);
const tks=[...document.querySelectorAll('svg .tk')],lks=[...document.querySelectorAll('svg .lk')];
const info=document.getElementById('tlinfo'),info0=info.innerHTML;let sel=-1;
function walk(i,adj,seen){for(const j of adj[i])if(!seen.has(j)){seen.add(j);walk(j,adj,seen)}}
function esc(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
function show(i){sel=i;tks.forEach(g=>g.classList.remove('sel','dim'));lks.forEach(l=>l.classList.remove('dim','on'));
if(i<0){info.innerHTML=info0;return}
const on=new Set([i]);walk(i,TL.preds,on);walk(i,TL.succs,on);
tks.forEach(g=>{const k=+g.dataset.i;if(!on.has(k))g.classList.add('dim');if(k===i)g.classList.add('sel')});
lks.forEach(l=>{const a=+l.dataset.a,b=+l.dataset.b;if(on.has(a)&&on.has(b))l.classList.add('on');else l.classList.add('dim')});
const t=TL.info[i],f=(k,v)=>v?`<span class='note'>${k}</span> ${esc(v)} &nbsp; `:'';
const nm=a=>a.map(j=>esc(TL.info[j].id)).join(', ')||'none';
info.innerHTML=`<b>${esc(t.id)}</b> &middot; ${esc(t.phase)}<div>${esc(t.title)}</div><div>`+f('State',t.state)+
f('Who',t.owner)+f('Version',t.version)+f('Date',t.date)+f('Ref',t.ref)+`</div>`+(t.note?`<div class='note'>${esc(t.note)}</div>`:'')+
`<div class='note'>After: ${nm(TL.preds[i])} &middot; Before: ${nm(TL.succs[i])}</div>`}
tks.forEach(g=>g.addEventListener('click',e=>{e.stopPropagation();const i=+g.dataset.i;show(i===sel?-1:i)}));
document.getElementById('tlsvg').addEventListener('click',()=>show(-1));
document.querySelectorAll('.filters button').forEach(b=>b.addEventListener('click',()=>{const f=b.dataset.f;tks.forEach(g=>{const s=g.getAttribute('class').match(/s-(\\w+)/)[1];g.classList.toggle('fo',!(f==='all'||s===f||(f==='open'&&s!=='done')))})}));
const sc=document.querySelector('.tlscroll');sc.scrollLeft=Math.max(0,TL.today-sc.clientWidth*0.55);
"""


def _short(s: str, n: int = 13) -> str:
    return s if len(s) <= n else s[:n - 1] + "…"


def timeline(data: dict, cur_task) -> tuple[str, str]:
    """The timeline: one lane per domain, dated tasks by day of activity (compressed axis, breaks over GAP_DAYS),
    undated tasks after today by rank of their links; returns (html, json of the links and details)."""
    lanes = dict(DOMAINS)
    recs, byid = [], {}
    for p in data["phase"]:
        prev = None
        for t in p["tasks"]:
            dom = t.get("domain", p.get("domain"))
            if dom not in lanes:
                raise SystemExit(f"{t['id']}: domain {dom!r} not one of {', '.join(lanes)}")
            if t["id"] in byid:
                raise SystemExit(f"task id {t['id']!r} twice")
            r = {"t": t, "p": p, "dom": dom, "i": len(recs),
                 "impl": [prev["id"]] if prev is not None and t.get("chain", True) else [],
                 "expl": list(t.get("after", []))}
            byid[t["id"]] = r
            recs.append(r)
            prev = t
    for r in recs:
        for x in r["expl"]:
            if x not in byid:
                raise SystemExit(f"{r['t']['id']}: after {x!r} is not a task id")
    preds = [[byid[x]["i"] for x in r["impl"] + r["expl"]] for r in recs]
    succs = [[] for _ in recs]
    for i, ps in enumerate(preds):
        for j in ps:
            succs[j].append(i)

    rank: dict = {}

    def rk(i, stack=()):
        if i in rank:
            return rank[i]
        if recs[i]["t"].get("date"):
            return -1
        if i in stack:
            raise SystemExit(f"cycle of links through {recs[i]['t']['id']}")
        rank[i] = max((rk(j, stack + (i,)) + 1 for j in preds[i]), default=0)
        return rank[i]

    cols: dict = {}   # column key -> lane -> [rec]
    for r in recs:
        d = r["t"].get("date")
        key = (0, d) if d else (1, rk(r["i"]))
        r["col"] = key
        cols.setdefault(key, {}).setdefault(r["dom"], []).append(r)
    keys = sorted(cols)
    lane_rows = {k: 1 for k in lanes}
    for key in keys:
        for dom, lst in cols[key].items():
            lane_rows[dom] = max(lane_rows[dom], min(len(lst), STACK))
    lane_y, y = {}, AXIS_H
    for dom, _ in DOMAINS:
        lane_y[dom] = y
        y += lane_rows[dom] * ROW_H + 2 * LANE_PAD
    height = y
    svg_a, svg_b, x, prev_date, today_x, last_year = [], [], 10, None, None, None
    for key in keys:
        if key[0] == 0:
            d = datetime.date.fromisoformat(key[1])
            if prev_date and (d - prev_date).days > GAP_DAYS:
                svg_a.append(f"<path class='brk' d='M{x + BREAK_W / 2 - 4} {AXIS_H - 6} l8 0 M{x + BREAK_W / 2 - 4} "
                             f"{AXIS_H - 2} l8 0 M{x + BREAK_W / 2} {AXIS_H} V{height}'/>")
                x += BREAK_W
            prev_date = d
            lab = f"{d.day} {MONTHS[d.month - 1]}"
            top = str(d.year) if d.year != last_year else ""
            last_year = d.year
        else:
            if today_x is None:
                today_x = x + 6
                x += 14
            lab, top = f"+{key[1] + 1}", ""
        nsub = max(-(-len(lst) // STACK) for lst in cols[key].values())
        w = nsub * COL_W
        svg_a.append(f"<line class='axl' x1='{x}' x2='{x}' y1='{AXIS_H - 14}' y2='{height}'/>")
        if top:
            svg_a.append(f"<text class='ax' x='{x + 4}' y='14' style='font-weight:600'>{_e(top)}</text>")
        svg_a.append(f"<text class='ax' x='{x + 4}' y='{AXIS_H - 18}'>{_e(lab)}</text>")
        for dom, lst in cols[key].items():
            for j, r in enumerate(lst):
                r["x"] = x + (j // STACK) * COL_W + (COL_W - PILL_W) / 2
                r["y"] = lane_y[dom] + LANE_PAD + (j % STACK) * ROW_H + (ROW_H - PILL_H) / 2
        x += w
    if today_x is None:
        today_x = x + 6
        x += 14
    width = x + 20
    lanes_svg = [f"<rect class='lane{' alt' if k % 2 else ''}' x='0' y='{lane_y[dom]}' width='{width}' "
                 f"height='{lane_rows[dom] * ROW_H + 2 * LANE_PAD}'/>" for k, (dom, _) in enumerate(DOMAINS)]
    today = datetime.date.today()
    svg_a.append(f"<line class='today' x1='{today_x}' x2='{today_x}' y1='4' y2='{height}'/>"
                 f"<text class='todayt' x='{today_x + 4}' y='14'>today {today.day} "
                 f"{MONTHS[today.month - 1]}, then to come by the links</text>")
    for i, ps in enumerate(preds):
        b = recs[i]
        for j in ps:
            a = recs[j]
            explicit = a["t"]["id"] in b["expl"]
            if a["x"] == b["x"] and not explicit:
                x1, y1, x2, y2 = a["x"] + PILL_W / 2, a["y"] + PILL_H, b["x"] + PILL_W / 2, b["y"]
                if y2 < y1:
                    y1, y2 = a["y"], b["y"] + PILL_H
                d = f"M{x1} {y1} L{x2} {y2}"
            else:
                x1, y1, x2, y2 = a["x"] + PILL_W, a["y"] + PILL_H / 2, b["x"], b["y"] + PILL_H / 2
                dx = max(30.0, (x2 - x1) / 2)
                d = f"M{x1} {y1} C{x1 + dx} {y1} {x2 - dx} {y2} {x2} {y2}"
            mk = " marker-end='url(#arr)'" if explicit else ""
            svg_b.append(f"<path class='lk{' x' if explicit else ''}' data-a='{j}' data-b='{i}' d='{d}'{mk}/>")
    for r in recs:
        t = r["t"]
        lab, ico, cls = STATES[t["state"]]
        cur = " cur" if cur_task is not None and t is cur_task else ""
        svg_b.append(f"<g class='tk {cls}{cur}' data-i='{r['i']}'><title>{_e(t['id'])}: {_e(t['title'])} ({_e(lab)})"
                     f"</title><rect x='{r['x']}' y='{r['y']}' width='{PILL_W}' height='{PILL_H}' rx='5'/>"
                     f"<text x='{r['x'] + 6}' y='{r['y'] + 15}'>{ico} {_e(_short(t['id']))}</text></g>")
    svg = (f"<svg id='tlsvg' width='{width}' height='{height}' role='img' aria-label='Timeline of the tasks by "
           f"domain'><defs><marker id='arr' viewBox='0 0 8 8' refX='7' refY='4' markerWidth='7' markerHeight='7' "
           f"orient='auto'><path d='M0 0 L8 4 L0 8 z' fill='context-stroke'/></marker></defs>"
           + "".join(lanes_svg) + "".join(svg_a) + "".join(svg_b) + "</svg>")
    left = (f"<div class='tllanes'><div style='height:{AXIS_H}px;border-top:0'></div>" +
            "".join(f"<div style='height:{lane_rows[dom] * ROW_H + 2 * LANE_PAD}px'>{_e(name)}</div>"
                    for dom, name in DOMAINS) + "</div>")
    legend = ("<div class='legend'>" + "".join(f"<span>{v[1]} {_e(v[0])}</span>" for v in STATES.values()) +
              "<span><svg width='34' height='10'><path d='M2 5 H32' stroke='currentColor' stroke-width='1' opacity='.5'/>"
              "</svg> next in its phase</span><span><svg width='34' height='10'><path d='M2 5 H28' stroke='currentColor' "
              "stroke-width='1.6'/><path d='M26 1 L32 5 L26 9 z' fill='currentColor'/></svg> prerequisite from another "
              "phase</span><span>axis: days of activity (not to scale), breaks over a month; after today: order of "
              "the links</span></div>")
    page = ("<div class='bleed'>" + legend + f"<div class='tlwrap'>{left}<div class='tlscroll'>{svg}</div></div>"
            "<div class='info' id='tlinfo'><span class='note'>Click a task: its prerequisites and followers light up, "
            "its detail shows here. Click again or on the background to clear.</span></div></div>")
    info = [{"id": r["t"]["id"], "title": r["t"]["title"], "phase": r["p"]["title"],
             "state": STATES[r["t"]["state"]][0], "owner": OWNERS.get(r["t"].get("owner"), ""),
             "version": r["t"].get("version", ""), "date": r["t"].get("date", ""), "ref": r["t"].get("ref", ""),
             "note": r["t"].get("note", "")} for r in recs]
    js = json.dumps({"preds": preds, "succs": succs, "info": info, "today": today_x}).replace("</", "<\\/")
    return page, js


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
           f"<title>{_e(m.get('title', 'Progress'))}</title><style>{CSS}{TL_CSS}</style></head><body><main>",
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
    tl_html, tl_js = timeline(data, cur[1] if cur else None)
    out.append("<h2>Timeline by domain</h2>" + tl_html)
    out.append("<h2>Detail by phase</h2><div class='filters' role='group' aria-label='Filter the tasks'>"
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
        opened = ""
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
    out.append(f"</main><script type='application/json' id='tldata'>{tl_js}</script><script>{JS}{TL_JS}</script>"
               "</body></html>")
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
