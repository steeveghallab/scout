"""Build docs/<name>.html, the readable view of one backlog (default name: backlog), from docs/backlog/ only:
the section of index.md after the line `<!-- <name> -->`, each item's row read from docs/backlog/<ID>.md.

The # shown is the position of the line in index.md, counted here: no order number is written down.
A line whose # cell holds a label keeps it, and takes no number: a feature (`F1`), or a subtask
(`S4.A1`, inside a <details> group of index.md) shown under its parent line when that line is above it,
else as its own card. A line whose ID is `V<n>.<m>` is a subtask of `V<n>` the same way, grouped by the `### `
heading above its table, with no number.
A line of the `## MVP Version 2.0` section is marked `v2`; the page filters All / MVP / Version 2.0 on it.
Each card copies `/build-item <ID>` on backlog backlog-vercel's page, `/fix-item <ID>` on the others.

Usage:
    python scripts/make_backlog_html.py [name]   # then open docs/<name>.html in a browser
"""
import html
import json
import re
import sys
from pathlib import Path

DOCS = Path(__file__).parent.parent / "docs"
SPLIT = DOCS / "backlog"
NAME = sys.argv[1] if len(sys.argv) > 1 else "backlog"
TITLE = "Scout — " + NAME
SKILL = "/build-item " if NAME == "backlog-vercel" else "/fix-item "
SECTION, inside = [], False
for line in (SPLIT / "index.md").read_text(encoding="utf-8").splitlines():
    mark = re.fullmatch(r"<!-- (\S+) -->", line)
    if mark:
        inside = mark.group(1) == NAME
    elif inside:
        SECTION.append(line)
if not SECTION:
    sys.exit(f"no <!-- {NAME} --> section in {SPLIT / 'index.md'}")


def md_inline(text):
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    return re.sub(r"`(.+?)`", r"<code>\1</code>", text)


LABEL = re.compile(r"|F\d+|S\d+\.[A-Z]?\d+")
rows, phase, group, rank = [], "", "", 0
for line in SECTION:
    if line.startswith("## "):
        phase = line[3:].strip()
        continue
    m = re.match(r"<summary><b>(.+?)</b>|### (.+)", line)
    if m:
        group = m.group(1) or m.group(2).strip()
        continue
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    if len(cells) != 5 or not LABEL.fullmatch(cells[0]):
        continue
    row = (SPLIT / f"{cells[1]}.md").read_text(encoding="utf-8").splitlines()[-1]
    _, iid, plugin, rule, bug, fix, check, data, unit, after, state = [c.strip() for c in row.strip().strip("|").split("|")]
    parent = re.match(r"(S\d+)\.", cells[0]) or re.fullmatch(r"(V\d+)\.\d+", cells[1])
    above = parent and next((r for r in rows if r["id"] == parent.group(1)), None)
    if not cells[0] and not above:
        rank += 1
    n = cells[0] or ("" if above else str(rank))
    item = {"n": n, "id": iid, "plugin": plugin, "phase": phase, "v2": phase == "MVP Version 2.0", "rule": md_inline(rule), "bug": md_inline(bug),
            "fix": md_inline(fix), "check": md_inline(check), "data": md_inline(data), "unit": md_inline(unit), "cmd": SKILL + iid,
            "after": after, "done": state == "Done" or state.startswith(("Replaced by", "Not needed")), "tested": state == "To be tested", "state": state or "Open", "subs": []}
    if above:
        item["group"] = group
        above["subs"].append(item)
    else:
        rows.append(item)

page = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>__TITLE__</title>
<style>
:root{--bg:#f7f7f5;--card:#fff;--text:#1d1d1b;--muted:#6b6b66;--line:#e2e1dc;--accent:#2f5dbf;--done:#2e7d4f;--tested:#b26a00;--code:#f0efea}
@media (prefers-color-scheme:dark){:root{--bg:#161615;--card:#20201e;--text:#ecebe6;--muted:#a3a29c;--line:#34332f;--accent:#7fa2ea;--done:#5cbf85;--tested:#e0a040;--code:#2a2a27}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,sans-serif}
header{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);padding:12px 16px;z-index:2}
h1{font-size:18px;margin:0 0 8px}.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
input,select{font:inherit;padding:6px 8px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--text)}
input{flex:1;min-width:180px}.count{color:var(--muted);font-size:13px}
main{max-width:1000px;margin:0 auto;padding:8px 16px 40px}h2{font-size:15px;margin:24px 0 8px;color:var(--muted)}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 14px;margin:8px 0}
.card.done{border-left:4px solid var(--done);opacity:.75}.top{display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}
.num{color:var(--muted);font-size:13px}.id{font-weight:700;color:var(--accent)}.pl{font-weight:600}
.badge{margin-left:auto;font-size:12px;padding:2px 8px;border-radius:10px;border:1px solid var(--line);color:var(--muted)}
.done .badge{color:var(--done);border-color:var(--done)}
.tested .badge{color:var(--tested);border-color:var(--tested)}
.row{margin-top:6px}.row b.k{display:inline-block;min-width:92px;color:var(--muted);font-weight:600}
code{background:var(--code);padding:1px 4px;border-radius:4px;font-size:13px;word-break:break-word}
.cmd{display:flex;gap:6px;margin-top:8px}.cmd code{flex:1;padding:6px 8px}
summary{cursor:pointer;font-weight:600}details.subs{margin-top:10px}details.grp{margin:6px 0 6px 12px}.card.sub{margin-left:12px}
button{font:inherit;font-size:13px;border:1px solid var(--line);background:var(--card);color:var(--text);border-radius:6px;padding:4px 10px;cursor:pointer}
</style></head><body>
<header><h1>__TITLE__</h1><div class="bar">
<input id="q" placeholder="Search plugin, issue, bug…"><select id="ph"><option value="">All phases</option></select>
<select id="st"><option value="">All</option><option value="open">Open</option><option value="testing">To be tested</option><option value="done">Done</option></select>
<select id="mvp"><option value="">All</option><option value="mvp">MVP</option><option value="v2">Version 2.0</option></select>
<span class="count" id="count"></span></div></header><main id="list"></main>
<script>
const ROWS=__ROWS__;
const ph=document.getElementById('ph'),q=document.getElementById('q'),st=document.getElementById('st'),mvp=document.getElementById('mvp');
[...new Set(ROWS.map(r=>r.phase))].forEach(p=>{const o=document.createElement('option');o.value=o.textContent=p;ph.appendChild(o)});
function cmdBox(c){return '<div class="cmd"><code>'+c+'</code><button onclick="copyCmd(this)">Copy</button></div>'}
function copyOld(code){const sel=getSelection(),r=document.createRange();r.selectNodeContents(code);sel.removeAllRanges();sel.addRange(r);
try{return document.execCommand('copy')}catch(e){return false}}
function copyCmd(btn){const code=btn.previousElementSibling,c=code.textContent;
const show=ok=>{btn.textContent=ok?'Copied':'Select + Ctrl+C';setTimeout(()=>btn.textContent='Copy',2000)};
const fallback=()=>show(copyOld(code));
if(navigator.clipboard&&window.isSecureContext)navigator.clipboard.writeText(c).then(()=>show(true),fallback);else fallback()}
function card(r,sub){return '<div class="card'+(sub?' sub':'')+(r.done?' done':'')+(r.tested?' tested':'')+'"><div class="top">'+(r.n?'<span class="num">#'+r.n+'</span>':'')+'<span class="id">'+r.id+'</span><span class="pl">'+r.plugin+'</span><span class="badge">'+r.state+'</span></div>'
+(sub?'':'<div class="row"><b class="k">Requirement</b> '+r.rule+'</div>')+'<div class="row"><b class="k">Today</b> '+r.bug+'</div><div class="row"><b class="k">Fix</b> '+r.fix+'</div><div class="row"><b class="k">Expected</b> '+r.check+'</div><div class="row"><b class="k">Test live</b> '+r.data+'</div>'+(r.unit?'<div class="row"><b class="k">Unit test</b> '+r.unit+'</div>':'')
+(r.after?'<div class="row"><b class="k">Depends on</b> '+r.after+'</div>':'')+cmdBox(r.cmd)+subs(r)+'</div>'}
function subs(r){if(!r.subs.length)return '';const done=l=>l.filter(x=>x.done).length;
let h='<details class="subs"><summary>Subtasks ('+r.subs.length+', '+done(r.subs)+' done)</summary>';
for(const g of [...new Set(r.subs.map(x=>x.group))]){const l=r.subs.filter(x=>x.group===g);
h+='<details class="grp"><summary>'+g+' ('+l.length+', '+done(l)+' done)</summary>'+l.map(x=>card(x,true)).join('')+'</details>'}
return h+'</details>'}
function draw(){const t=q.value.toLowerCase();let last='',html='',n=0,d=0;
for(const r of ROWS){if(ph.value&&r.phase!==ph.value)continue;if(mvp.value&&r.v2!==(mvp.value==='v2'))continue;if(st.value==='open'&&(r.done||r.tested))continue;if(st.value==='testing'&&!r.tested)continue;if(st.value==='done'&&!r.done)continue;
if(t&&!(r.id+' '+r.plugin+' '+r.bug+' '+r.fix+' '+r.subs.map(x=>x.id+' '+x.plugin).join(' ')).toLowerCase().includes(t))continue;
if(r.phase!==last){html+='<h2>'+r.phase+'</h2>';last=r.phase}n++;if(r.done)d++;html+=card(r,false)}
document.getElementById('list').innerHTML=html||'<p>No line matches.</p>';document.getElementById('count').textContent=n+' lines, '+d+' done'}
[q,ph,st,mvp].forEach(e=>e.addEventListener('input',draw));draw();
</script></body></html>"""
(DOCS / f"{NAME}.html").write_text(page.replace("__TITLE__", TITLE).replace("__ROWS__", json.dumps(rows, ensure_ascii=False)), encoding="utf-8")
subs = [x for r in rows for x in r["subs"]]
print(f"{NAME}.html: {len(rows)} lines, {sum(r['done'] for r in rows)} done; "
      f"{len(subs)} subtasks, {sum(x['done'] for x in subs)} done")
