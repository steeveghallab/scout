"""Build docs/backlog.html, the readable view of the backlog, from docs/backlog/ only: index.md gives the order of
the releases and of their folders, each docs/backlog/<folder>/<ID>.md one ticket.

A ticket is under the release its **Release** cell names, else under the one that lists its folder; a finished
release, no longer in index.md, comes after the others, newest first, then `Done`: the closed tickets with no
release. In a release: one closed card per folder, in the order of index.md, with the number of its tickets left and
closed, subtasks counted; inside, the tickets by ID. A search opens the cards it shows.
An opened ticket shows its title, what is wrong (the Before of Expected behavior), what will change (its After), when
it is finished and what is not included, an empty part hidden; its other fields are in a closed "Technical details".
The # shown is the position of the ticket, counted here: no order number is written down.
A ticket whose # cell holds a label keeps it, and takes no number: a feature (`F1`), or a subtask (`S46.B2`),
shown under its parent when both are in the same release and folder, else on its own. A ticket whose ID is `V<n>.<m>` is a
subtask of `V<n>` the same way, with no number.
The page filters on the release. A card whose Proposed fix starts with "Check only." copies `/grill <ID>`,
each other V card `/build-item <ID>`, every other card `/fix-item <ID>`.

Usage:
    python scripts/make_backlog_html.py   # then open docs/backlog.html in a browser
"""
import html
import json
import re
from pathlib import Path

DOCS = Path(__file__).parent.parent / "docs"
SPLIT = DOCS / "backlog"
TITLE = "Scout backlog"


def md_inline(text):
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    return re.sub(r"`(.+?)`", r"<code>\1</code>", text)


def command(iid, fix):
    """The command a card copies."""
    if fix.startswith("Check only."):
        return f"/grill {iid}"
    return f"/build-item {iid}" if iid.startswith("V") else f"/fix-item {iid}"


def cells_of(line):
    """The cells of a line of a table."""
    return [c.strip() for c in line.strip().strip("|").split("|")]


def points(text):
    """The points of a cell, separated by `<br>`."""
    return [md_inline(point.strip()) for point in text.split("<br>") if point.strip()]


def number_key(text):
    """Sorts `D9` before `D10`, and `S85` before `S85.1`."""
    return [(part.isdigit(), int(part) if part.isdigit() else 0, part) for part in re.findall(r"\d+|\D+", text)]


def folders_by_release():
    """The folders of each `## ` section of index.md, in its order."""
    found = {}
    for line in (SPLIT / "index.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            found[line[3:].strip()] = []
        elif found and (m := re.fullmatch(r"- `(.+)`", line)):
            found[list(found)[-1]].append(m.group(1))
    return found


def read_item(path, section):
    """A ticket's card, from its file: its title, then its line, the last, read with the table's header."""
    lines = path.read_text(encoding="utf-8").splitlines()
    cell = dict(zip(cells_of(lines[2]), cells_of(lines[-1]), strict=True))
    n, iid, plugin, rule, bug, fix, check, data, unit, after, release, state = [cell[name] for name in (
        "#", "Issue", "Plugin", "Requirement", "Today", "Proposed fix", "Expected behavior", "Test live", "Unit test",
        "Depends on", "Release", "Status")]
    title = lines[0].removeprefix("# ")
    if "`" in plugin:  # file names: shown in the technical details
        title = title.removeprefix(f"{plugin}: ")
    told = re.fullmatch(r"\*\*Before\*\*:?\s*(.+?)\s*\*\*After\*\*:?\s*(.+)", check)
    wrong, change = told.groups() if told else (bug, check)
    return {"n": n, "id": iid, "title": md_inline(title), "wrong": md_inline(wrong), "change": md_inline(change),
            "finished": points(cell.get("Finished when", "")), "excluded": points(cell.get("Not included", "")),
            "plugin": plugin, "folder": path.parent.name,
            "phase": NAMED.get(release, f"Release {release}") if release else section,
            "rule": md_inline(rule), "bug": md_inline(bug), "fix": md_inline(fix), "check": md_inline(check),
            "data": md_inline(data), "unit": md_inline(unit), "cmd": command(iid, fix), "after": after,
            "done": state == "Done" or state.startswith(("Replaced by", "Not needed")),
            "tested": state == "To be tested", "state": state or "Open", "subs": []}


def card_label(folder, rows):
    """`Working nomads: 3 tickets left, 1 closed`: the folder's name and its tickets, subtasks counted."""
    tickets = [t for row in rows for t in [row, *row["subs"]]]
    closed = sum(t["done"] for t in tickets)
    left = len(tickets) - closed
    name = re.sub("[-_]", " ", folder)
    return (f"{name[0].upper()}{name[1:]}: {left} ticket{'' if left == 1 else 's'} left"
            + (f", {closed} closed" if closed else ""))


SECTIONS = folders_by_release()
NAMED = {m.group(1): section for section in SECTIONS if (m := re.match(r"Release ([\w.]+):", section))}
items = [read_item(path, section) for section, folders in SECTIONS.items() for folder in folders
         for path in sorted((SPLIT / folder).glob("*.md"), key=lambda p: number_key(p.stem))]
finished = sorted({i["phase"] for i in items} - set(SECTIONS), key=number_key, reverse=True)
phases = [s for s in SECTIONS if s != "Done"] + finished + ["Done"]
items.sort(key=lambda i: phases.index(i["phase"]))
by_place = {(i["phase"], i["folder"], i["id"]): i for i in items}
cards, rank = {}, 0
for item in items:
    parent = re.match(r"(S\d+)\.", item["n"]) or re.fullmatch(r"(V\d+)\.\d+", item["id"])
    above = parent and by_place.get((item["phase"], item["folder"], parent.group(1)))
    if above:
        above["subs"].append(item)
        continue
    if not item["n"]:
        rank += 1
        item["n"] = str(rank)
    cards.setdefault((item["phase"], item["folder"]), []).append(item)
groups = [{"phase": phase, "label": card_label(folder, rows), "rows": rows} for (phase, folder), rows in cards.items()]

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
summary{cursor:pointer;font-weight:600}details.subs,details.tech{margin-top:10px}.part{margin-top:8px}.part b.k{display:block}.card.sub{margin-left:12px}
.group{border:1px solid var(--line);border-radius:8px;padding:10px 14px;margin:8px 0}
button{font:inherit;font-size:13px;border:1px solid var(--line);background:var(--card);color:var(--text);border-radius:6px;padding:4px 10px;cursor:pointer}
</style></head><body>
<header><h1>__TITLE__</h1><div class="bar">
<input id="q" placeholder="Search plugin, issue, bug…"><select id="ph"><option value="">All releases</option></select>
<select id="st"><option value="">All</option><option value="open">Open</option><option value="testing">To be tested</option><option value="done">Done</option></select>
<span class="count" id="count"></span></div></header><main id="list"></main>
<script>
const GROUPS=__GROUPS__;
const ph=document.getElementById('ph'),q=document.getElementById('q'),st=document.getElementById('st');
[...new Set(GROUPS.map(g=>g.phase))].forEach(p=>{const o=document.createElement('option');o.value=o.textContent=p;ph.appendChild(o)});
function cmdBox(c){return '<div class="cmd"><code>'+c+'</code><button onclick="copyCmd(this)">Copy</button></div>'}
function copyOld(code){const sel=getSelection(),r=document.createRange();r.selectNodeContents(code);sel.removeAllRanges();sel.addRange(r);
try{return document.execCommand('copy')}catch(e){return false}}
function copyCmd(btn){const code=btn.previousElementSibling,c=code.textContent;
const show=ok=>{btn.textContent=ok?'Copied':'Select + Ctrl+C';setTimeout(()=>btn.textContent='Copy',2000)};
const fallback=()=>show(copyOld(code));
if(navigator.clipboard&&window.isSecureContext)navigator.clipboard.writeText(c).then(()=>show(true),fallback);else fallback()}
function part(name,list){list=list.filter(Boolean);if(!list.length)return '';return '<div class="part"><b class="k">'+name+'</b>'+list.map(x=>'<div>'+x+'</div>').join('')+'</div>'}
function card(r,sub){return '<div class="card'+(sub?' sub':'')+(r.done?' done':'')+(r.tested?' tested':'')+'"><div class="top">'+(r.n?'<span class="num">#'+r.n+'</span>':'')+'<span class="id">'+r.id+'</span><span class="pl">'+r.title+'</span><span class="badge">'+r.state+'</span></div>'
+part('What is wrong?',[r.wrong])+part('What will change?',[r.change])+part('It is finished when',r.finished)+part('Not included',r.excluded)
+'<details class="tech"><summary>Technical details</summary><div class="row"><b class="k">Files</b> '+r.plugin+'</div>'+(sub?'':'<div class="row"><b class="k">Requirement</b> '+r.rule+'</div>')+'<div class="row"><b class="k">Today</b> '+r.bug+'</div><div class="row"><b class="k">Fix</b> '+r.fix+'</div><div class="row"><b class="k">Test live</b> '+r.data+'</div>'+(r.unit?'<div class="row"><b class="k">Unit test</b> '+r.unit+'</div>':'')
+(r.after?'<div class="row"><b class="k">Depends on</b> '+r.after+'</div>':'')+'</details>'+cmdBox(r.cmd)+subs(r)+'</div>'}
function subs(r){if(!r.subs.length)return '';const done=l=>l.filter(x=>x.done).length;
return '<details class="subs"><summary>Subtasks ('+r.subs.length+', '+done(r.subs)+' done)</summary>'+r.subs.map(x=>card(x,true)).join('')+'</details>'}
function draw(){const t=q.value.toLowerCase();let last='',html='',n=0,d=0;
for(const g of GROUPS){if(ph.value&&g.phase!==ph.value)continue;let cards='';
for(const r of g.rows){if(st.value==='open'&&(r.done||r.tested))continue;if(st.value==='testing'&&!r.tested)continue;if(st.value==='done'&&!r.done)continue;
if(t&&!(r.id+' '+r.title+' '+r.plugin+' '+r.wrong+' '+r.change+' '+r.bug+' '+r.fix+' '+r.subs.map(x=>x.id+' '+x.plugin).join(' ')).toLowerCase().includes(t))continue;
n++;if(r.done)d++;cards+=card(r,false)}
if(!cards)continue;if(g.phase!==last){html+='<h2>'+g.phase+'</h2>';last=g.phase}
html+='<details class="group"'+(t?' open':'')+'><summary>'+g.label+'</summary>'+cards+'</details>'}
document.getElementById('list').innerHTML=html||'<p>No line matches.</p>';document.getElementById('count').textContent=n+' lines, '+d+' done'}
const F={q,ph,st},h0=new URLSearchParams(location.hash.slice(1));for(const k in F)if(h0.has(k))F[k].value=h0.get(k);
function save(){const p=new URLSearchParams();for(const k in F)if(F[k].value)p.set(k,F[k].value);history.replaceState(null,'',p.toString()?'#'+p:location.pathname+location.search)}
[q,ph,st].forEach(e=>e.addEventListener('input',()=>{save();draw()}));draw();
</script></body></html>"""
(DOCS / "backlog.html").write_text(page.replace("__TITLE__", TITLE).replace("__GROUPS__", json.dumps(groups, ensure_ascii=False)), encoding="utf-8")
rows = [r for g in groups for r in g["rows"]]
subs = [x for r in rows for x in r["subs"]]
print(f"backlog.html: {len(groups)} cards, {len(rows)} lines, {sum(r['done'] for r in rows)} done; "
      f"{len(subs)} subtasks, {sum(x['done'] for x in subs)} done")
