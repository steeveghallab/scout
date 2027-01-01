"""Tests that the docs agree with each other: the backlogs (docs/backlog/) and the guidance that reads them."""
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent


def _claude_docs():
    """The .md files under .claude/, without other tickets' worktrees (.claude/worktrees/)."""
    worktrees = ROOT / ".claude/worktrees"
    return sorted(p for p in (ROOT / ".claude").rglob("*.md") if worktrees not in p.parents)


def _build_page(tmp_path):
    """The page make_backlog_html.py builds from tmp_path/docs/backlog/, and its cards: one per folder of a release."""
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    shutil.copy(ROOT / "scripts/make_backlog_html.py", scripts)
    run = subprocess.run([sys.executable, str(scripts / "make_backlog_html.py")], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-300:]
    page = (tmp_path / "docs/backlog.html").read_text(encoding="utf-8")
    return page, json.loads(re.search(r"const GROUPS=(.*);\n", page).group(1))


def _rows(groups):
    """The tickets of the cards, in the order of the page, each with its subtasks in `subs`."""
    return [row for group in groups for row in group["rows"]]


HEAD = ("| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on "
        "| Release | Status |")


def _sample_page(tmp_path, index, items):
    """The page of a sample backlog, and its cards. `items`: the file `<folder>/<ID>` -> (# cell, Release, Status)."""
    docs = tmp_path / "docs"
    for name, (n, release, state) in items.items():
        path = docs / "backlog" / f"{name}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# p: b\n\n{HEAD}\n|---|\n| {n} | {path.stem} | p | r | b | f | c | d | u |  | {release} | {state} |\n",
                        encoding="utf-8")
    (docs / "backlog" / "index.md").write_text(index, encoding="utf-8")
    return _build_page(tmp_path)


ONE = ("## Release 1: a\n\n- `x`\n\n## Done\n", {"x/D1": ("", "", "Open")})


def test_backlog_copy_button(tmp_path):
    page, _ = _sample_page(tmp_path, *ONE)
    copy = re.search(r"function copyCmd\(btn\)\{.*?\n(?=function |\[q)", page, re.S)
    assert copy, "no copyCmd function"
    body = copy.group(0)
    # "Copied" only after the clipboard write succeeds, with a fallback when it is blocked
    assert ".then(" in body and "Select + Ctrl+C" in body
    assert "execCommand('copy')" in page
    assert "setTimeout" in body


def test_viewer_filters_kept_in_url(tmp_path):
    """The page reads the search, release and status filters from the URL hash on load and writes them back
    to it on every change, so a refresh keeps the filtered view."""
    page, _ = _sample_page(tmp_path, *ONE)
    assert "const F={q,ph,st}" in page
    assert "new URLSearchParams(location.hash.slice(1))" in page
    assert "history.replaceState" in page
    assert "addEventListener('input',()=>{save();draw()})" in page


def test_viewer_order_and_subtasks(tmp_path):
    """A ticket is under the release its Release cell names, else under its folder's; the releases of index.md come
    first, then the finished ones, newest first, then Done. A subtask is under its parent when both are in the
    same release and folder, else its own line with its label. In a folder, the tickets follow their number."""
    _, groups = _sample_page(
        tmp_path, "## Release 1.10: now\n\n- `b`\n- `a`\n\n## Release 2.0: next\n\n- `c`\n\n## Done\n\n- `d`\n",
        {"a/D10": ("", "", "Open"), "a/D9": ("", "1.10", "Done"), "b/S4": ("", "", "Open"), "b/P1": ("S4.A1", "", "Open"),
         "c/P2": ("S4.A2", "", "Open"), "c/V8": ("", "", "Open"), "c/V8.1": ("", "", "Open"), "c/V7.1": ("", "", "Open"),
         "d/D1": ("", "1.2", "Done"), "d/D2": ("", "1.9", "Done"), "d/D3": ("", "", "Replaced by D1")})
    assert [(r["n"], r["id"], r["phase"], [s["id"] for s in r["subs"]]) for r in _rows(groups)] == [
        ("1", "S4", "Release 1.10: now", ["P1"]), ("2", "D9", "Release 1.10: now", []),
        ("3", "D10", "Release 1.10: now", []), ("S4.A2", "P2", "Release 2.0: next", []),
        ("4", "V7.1", "Release 2.0: next", []), ("5", "V8", "Release 2.0: next", ["V8.1"]),
        ("6", "D2", "Release 1.9", []), ("7", "D1", "Release 1.2", []), ("8", "D3", "Done", [])]


def test_viewer_one_card_per_folder(tmp_path):
    """The page shows one closed card per folder of a release, in the order of index.md: its name, the number of its
    tickets left and closed, subtasks counted, and its tickets inside. A subtask of another folder's ticket is in its
    own folder's card. A search opens the cards it shows."""
    page, groups = _sample_page(
        tmp_path, "## Release 1.7: b\n\n- `working_nomads`\n- `all-websites`\n\n## Release 1.8: c\n\n- `reed`\n\n## Done\n",
        {"working_nomads/P2": ("", "", "Open"), "working_nomads/P10": ("", "", "To be tested"),
         "working_nomads/P3": ("", "1.7", "Done"), "working_nomads/P4": ("", "1.0", "Done"),
         "working_nomads/P5": ("S4.A1", "", "Open"), "all-websites/S4": ("", "", "Open"),
         "all-websites/P6": ("S4.A2", "", "Needs answer"), "reed/P7": ("", "", "Open")})
    assert [(g["phase"], g["label"], [(r["id"], [s["id"] for s in r["subs"]]) for r in g["rows"]]) for g in groups] == [
        ("Release 1.7: b", "Working nomads: 3 tickets left, 1 closed", [("P2", []), ("P3", []), ("P5", []), ("P10", [])]),
        ("Release 1.7: b", "All websites: 2 tickets left", [("S4", ["P6"])]),
        ("Release 1.8: c", "Reed: 1 ticket left", [("P7", [])]),
        ("Release 1.0", "Working nomads: 0 tickets left, 1 closed", [("P4", [])])]
    assert """'<details class="group"'+(t?' open':'')+'><summary>'+g.label+'</summary>'""" in page


def test_viewer_shows_plain_summary_first(tmp_path):
    """An opened ticket shows its title, what is wrong, what will change, when it is finished and what is not included,
    then its other fields in a closed "Technical details". A ticket without the two new fields has no empty part; one
    with no Before and After shows its Today and Expected behavior. The header of index.md and the item skills ask for
    the new parts."""
    folder = tmp_path / "docs/backlog/x"
    folder.mkdir(parents=True)
    expected = "**Before**: it never ends. **After**: it stops."
    new = HEAD.replace("| Test live", "| Finished when | Not included | Test live")
    for iid, title, head, cells in [
            ("D1", "One search blocks the run", new, f"{expected} | 1. It stops.<br>2. The `run` says so. | Other websites."),
            ("D2", "`a.py`: No limit", HEAD, expected), ("D3", "jobicy: No limit", HEAD, "It stops.")]:
        plugin = "jobicy" if iid == "D3" else "`a.py`"
        (folder / f"{iid}.md").write_text(
            f"# {title}\n\n{head}\n|---|\n|  | {iid} | {plugin} | r | b | f | {cells} | d | u |  |  | Open |\n", encoding="utf-8")
    (tmp_path / "docs/backlog/index.md").write_text(ONE[0], encoding="utf-8")
    page, groups = _build_page(tmp_path)
    assert [tuple(r[k] for k in ("title", "wrong", "change", "finished", "excluded", "data")) for r in _rows(groups)] == [
        ("One search blocks the run", "it never ends.", "it stops.", ["1. It stops.", "2. The <code>run</code> says so."],
         ["Other websites."], "d"),
        ("No limit", "it never ends.", "it stops.", [], [], "d"),
        ("jobicy: No limit", "b", "It stops.", [], [], "d")]
    card = re.search(r"function card\(r,sub\)\{.*?\n(?=function )", page, re.S).group(0)
    plain, details = card.split('<details class="tech"><summary>Technical details</summary>')
    assert [plain.index(x) for x in ("r.title", "r.wrong", "r.change", "r.finished", "r.excluded")] == sorted(
        plain.index(x) for x in ("r.title", "r.wrong", "r.change", "r.finished", "r.excluded"))
    technical = ("r.plugin", "r.rule", "r.bug", "r.fix", "r.data", "r.unit", "r.after")
    assert all(x in details and x not in plain for x in technical)
    assert "if(!list.length)return ''" in page
    for doc in ("docs/backlog/index.md", *(f".claude/skills/{s}/SKILL.md" for s in ("fix-item", "build-item", "add-source"))):
        text = (ROOT / doc).read_text(encoding="utf-8")
        assert all(f"**{name}**" in text for name in PLAIN), f"{doc} does not ask for {PLAIN}"


LABEL = re.compile(r"|F\d+|S\d+\.[A-Z]?\d+")
CLOSED = re.compile(r"Done|Replaced by|Not needed")
# Done in no published version: no tag names them.
NO_RELEASE = {"D122", "D123", "V50", "V50.2", "V50.3"}


PLAIN = ["Finished when", "Not included"]


def _cells(line):
    """The cells of a line of a table."""
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _items():
    """Each ticket of docs/backlog/: its file -> the 12 cells every ticket has, from its line, the last of the file
    (without Finished when and Not included, which older tickets do not have)."""
    found = {}
    for path in sorted((ROOT / "docs/backlog").glob("*/*.md")):
        lines = path.read_text(encoding="utf-8").splitlines()
        found[path] = [c for name, c in zip(_cells(lines[2]), _cells(lines[-1]), strict=True) if name not in PLAIN]
    return found


def _lines():
    """The lines of docs/backlog/index.md."""
    return (ROOT / "docs/backlog/index.md").read_text(encoding="utf-8").splitlines()


def _folders():
    """Each folder docs/backlog/index.md lists, and its `## ` section, in order."""
    found, section = [], ""
    for line in _lines():
        section = line[3:] if line.startswith("## ") else section
        if section and (m := re.fullmatch(r"- `(.+)`", line)):
            found.append((m.group(1), section))
    return found


PLUGIN_ID = re.compile(r"[PSFL]\d")


def test_one_backlog_by_release():
    """docs/backlog/index.md holds only the order: every `## ` section a release (`Release <n>: …`) then `Done` last,
    each folder in one section. Every open ticket's folder is in a release and its Release cell is empty; a Done
    ticket names its release. No guidance names the old backlogs or their pages."""
    heads = [line[3:] for line in _lines() if line.startswith("## ")]
    assert heads[-1] == "Done" and all(re.match(r"Release [\w.]+: ", h) for h in heads[:-1]), heads
    names = [folder for folder, _ in _folders()]
    there = sorted(p.name for p in (ROOT / "docs/backlog").iterdir() if p.is_dir())
    assert sorted(names) == there, f"folders listed twice, not listed or not there: {sorted(set(names) ^ set(there))}"
    section, wrong = dict(_folders()), []
    for path, cells in _items().items():
        release, state = cells[10], cells[11]
        if not CLOSED.match(state):
            if section[path.parent.name] == "Done" or release:
                wrong.append(f"{path.stem} ({state}) in {section[path.parent.name]}, Release {release or 'empty'}")
        elif release and not re.fullmatch(r"\d+(\.\d+)+|Last", release):
            wrong.append(f"{path.stem}: Release {release}")
        elif state == "Done" and not release and path.stem not in NO_RELEASE:
            wrong.append(f"{path.stem} is Done with no Release")
    assert not wrong, f"{len(wrong)} tickets in the wrong release: {wrong[:5]}"
    assert not sorted((ROOT / "docs").glob("backlog-*.html")), "the old backlog pages still exist"
    old = re.compile(r"backlog-(docs|tooling|vercel)|make_backlog_html\.py <name>|make_backlog_html\.py backlog")
    guidance = [ROOT / "CLAUDE.md", ROOT / "README.md", ROOT / ".claude/settings.json", *_claude_docs(),
                *sorted((ROOT / "scripts").glob("*.py"))]
    for doc in guidance:
        for n, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
            assert not old.search(line), f"{doc.relative_to(ROOT)}:{n} names an old backlog: {line}"


def test_each_item_written_once():
    """Each item is written once: one file docs/backlog/<folder>/<ID>.md, its title, then the table header and its
    line; index.md holds no ticket. No docs/backlog*.md, no split_backlog.py, and no guidance names them."""
    folder = ROOT / "docs/backlog"
    assert not sorted((ROOT / "docs").glob("backlog*.md")), "docs/backlog*.md still exist"
    assert not (ROOT / "scripts/split_backlog.py").exists(), "scripts/split_backlog.py still exists"
    assert [p.name for p in folder.glob("*.md")] == ["index.md"], "a ticket is in no folder"
    items, seen = _items(), {}
    for path, cells in items.items():
        assert path.stem not in seen, f"{path.stem} is in {seen[path.stem]} and {path.parent.name}"
        seen[path.stem] = path.parent.name
        text = path.read_text(encoding="utf-8").splitlines()
        assert len(text) == 5 and re.match(r"# \S", text[0]) and text[2].startswith("| # | Issue |"), f"{path.name}: format"
        assert len(cells) == 12 and cells[1] == path.stem, f"{path.name}: its line holds {len(cells)} cells, ID {cells[1]}"
        plain = [(name, c) for name, c in zip(_cells(text[2]), _cells(text[-1])) if name in PLAIN]
        assert [name for name, _ in plain] in ([], PLAIN) and all(c for _, c in plain), f"{path.name}: {PLAIN} not filled"
    other = _lines()
    assert not [line for line in other if re.match(r"\|[^|]*\| [A-Z]\d+[\d.]* \|", line)], "index.md holds a ticket"
    gone = re.compile(r"backlog[-*a-z]*\.md|split_backlog")
    guidance = [ROOT / "CLAUDE.md", ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md")),
                *_claude_docs(), *sorted((ROOT / "scripts").glob("*.py"))]
    for doc in guidance:
        for n, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
            assert not gone.search(line), f"{doc.relative_to(ROOT)}:{n} names a deleted file: {line}"
    for line in other:
        assert not gone.search(line), f"docs/backlog/index.md names a deleted file: {line}"


def test_no_order_number_is_written():
    """The # cell is empty, or holds a subtask label (S4.A1) or a feature label (F1)."""
    wrong = [f"{path.stem}: # {cells[0]}" for path, cells in _items().items() if not LABEL.fullmatch(cells[0])]
    assert not wrong, f"{len(wrong)} order numbers are written: {wrong[:5]}"


def test_backlog_viewer_filters_lines_to_be_tested(tmp_path):
    """A line whose Status is `To be tested` is marked in the page and has its own filter, apart from Open and Done."""
    page, groups = _sample_page(tmp_path, ONE[0], {"x/D1": ("", "", "To be tested"), "x/D2": ("", "", ""), "x/D3": ("", "1", "Done")})
    assert {r["id"]: (r["tested"], r["done"]) for r in _rows(groups)} == {"D1": (True, False), "D2": (False, False), "D3": (False, True)}
    assert '<option value="testing">To be tested</option>' in page
    assert "st.value==='open'&&(r.done||r.tested)" in page and "st.value==='testing'&&!r.tested" in page


def _plain(text, page):
    """Cell text without its markup: the viewer's <b>/<code> and HTML escapes, or the backlog's ** and `."""
    if page:
        return html.unescape(re.sub(r"</?(?:b|code)>", "", text))
    return re.sub(r"`(.+?)`", r"\1", re.sub(r"\*\*(.+?)\*\*", r"\1", text))


def _page(tmp_path):
    """The page of a copy of docs/backlog/, and its cards."""
    shutil.copytree(ROOT / "docs/backlog", tmp_path / "docs/backlog")
    return _build_page(tmp_path)


def test_viewer_reads_split_backlog(tmp_path):
    """make_backlog_html.py builds docs/backlog.html from docs/backlog/ alone: the page holds every ticket, with
    the same cells, in its release."""
    section, fields = dict(_folders()), ("rule", "bug", "fix", "check", "data", "unit")
    named = {h.split(":")[0]: h for h in section.values()}
    expected = [(path.stem, c[2], named.get(f"Release {c[10]}", f"Release {c[10]}") if c[10] else section[path.parent.name],
                 *(_plain(x, False) for x in c[3:9]), c[9], c[11] or "Open") for path, c in _items().items()]
    _, groups = _page(tmp_path)
    shown = [(r["id"], r["plugin"], r["phase"], *(_plain(r[f], True) for f in fields), r["after"], r["state"])
             for row in _rows(groups) for r in [row, *row["subs"]]]
    assert expected, "no tickets in the backlog"
    assert sorted(shown) == sorted(expected), "backlog.html does not hold the tickets of the backlog"


def test_viewer_filters_by_release(tmp_path):
    """The page's release select lists each release that holds tickets, those of index.md first, in order, and a
    subtask is shown under its parent only when both are in the same release."""
    page, groups = _page(tmp_path)
    rows = _rows(groups)
    heads = [line[3:].strip() for line in _lines() if line.startswith("## Release")]
    shown = list(dict.fromkeys(r["phase"] for r in rows))
    listed = [h for h in heads if h in shown]
    assert shown[:len(listed)] == listed and shown[-1] == "Done" and len(shown) > 2
    assert '<select id="ph"><option value="">All releases</option></select>' in page
    assert all(s["phase"] == r["phase"] for r in rows for s in r["subs"])


@pytest.mark.parametrize("name", ["fix-item", "build-item"])
def test_item_skills_read_the_ticket(name):
    """/fix-item and /build-item read the ticket's file, and rebuild docs/backlog.html."""
    skill = (ROOT / f".claude/skills/{name}/SKILL.md").read_text(encoding="utf-8")
    assert "`cat docs/backlog/*/$ARGUMENTS.md`" in skill, "the skill does not read the item file"
    assert "**Release**" in skill, "the skill does not write the ticket's release"
    assert "`python scripts/make_backlog_html.py`" in skill, "the skill does not rebuild docs/backlog.html"


@pytest.mark.parametrize("name", ["fix-item", "build-item", "add-source"])
def test_item_skills_search_the_backlog(name):
    """/fix-item, /build-item and /add-source search the backlog and never read it whole: each search that prints
    titles shows 10 at most, and the open tickets that name a changed file are listed by ID only."""
    skill = (ROOT / f".claude/skills/{name}/SKILL.md").read_text(encoding="utf-8")
    assert "Search `docs/backlog/` (`grep`), never read it whole" in skill, "the skill may read the whole backlog"
    commands = [c for c in re.findall(r"`([^`]+)`", skill) if "docs/backlog/" in c and "|" in c]
    titles = [c for c in commands if '"^# "' in c or "head -qn1" in c]
    assert titles and all(c.endswith("| head -10") for c in titles), f"titles shown with no limit: {titles}"
    assert any("grep -LE" in c and "basename" in c for c in commands), "no search of the tickets naming a changed file"


@pytest.mark.parametrize("name", ["fix-item", "build-item"])
def test_item_skills_read_part_of_a_large_file(name):
    """/fix-item and /build-item read a code file whole up to 15,000 characters; in a larger one, its list of functions,
    the ones the ticket touches and each use of them. The plan says when a large file was read whole."""
    skill = (ROOT / f".claude/skills/{name}/SKILL.md").read_text(encoding="utf-8")
    read = re.search(r"^4\. The file\(s\) the line names.*?(?=^5\. )", skill, re.M | re.S).group()
    assert "completely" not in read, "the skill reads every code file whole"
    for rule in ("`wc -c <file>`", "15,000 characters or less: whole", "`grep -nE ", "each function the item touches",
                 '`grep -rnwE "<function>|<function>" src scripts tests', "Read whole only when"):
        assert rule in read, f"read 4 does not say: {rule}"
    assert "**Large file read whole:**" in skill, "the plan does not say when a large file was read whole"


def test_viewer_command_per_id(tmp_path):
    """A card whose Proposed fix starts with "Check only." copies `/grill <ID>`, each other V card
    `/build-item <ID>`, every other card `/fix-item <ID>`."""
    _, groups = _page(tmp_path)
    for r in (r for row in _rows(groups) for r in [row, *row["subs"]]):
        skill = ("/grill " if r["fix"].startswith("Check only.") else
                 "/build-item " if r["id"].startswith("V") else "/fix-item ")
        assert r["cmd"] == skill + r["id"], f"{r['id']} copies {r['cmd']}"


def test_live_test_profile():
    """The live-test profile is written once, in testing.md; backlog rows only give the test data."""
    assert "Every live test runs on the test profile of the profile the change is for" in (
        ROOT / ".claude/rules/testing.md").read_text(encoding="utf-8")
    lines = _lines()
    header = next(line for line in lines if line.startswith("| **Test live** |"))
    assert "SG_test" not in header
    rows = [cells for cells in _items().values() if not cells[0] and PLUGIN_ID.match(cells[1])]
    wrong = [f"{cells[1]}: {cells[7][:60]}" for cells in rows if re.search(r"[Pp]rofiles? \*\*\w+\*\*", cells[7])]
    assert not wrong, f"{len(wrong)} live tests name a profile: {wrong[:5]}"


def test_backlog_lines_name_their_requirement():
    """Every P, S, F and L line names the requirements.md section or architecture.md it comes from, and
    /fix-item reads it."""
    req = (ROOT / "docs/requirements.md").read_text(encoding="utf-8")
    sections = set(re.findall(r"^### (R\d+) ", req, re.M)) | {f"§{n}" for n in re.findall(r"^## (\d+)\. ", req, re.M)}
    lines = _lines()
    template = next(line for line in lines if line.startswith("| **Requirement** |"))
    assert "requirements.md" in template and "architecture.md" in template, "the template does not ask for the section"
    wrong = []
    for cells in (c for c in _items().values() if PLUGIN_ID.match(c[1])):
        named = re.findall(r"\bR\d+\b|§\d+", cells[3])
        if not (named or "architecture.md" in cells[3]) or any(s not in sections for s in named):
            wrong.append(f"{cells[1]}: {cells[3][:60]}")
    assert not wrong, f"{len(wrong)} lines name no existing section: {wrong}"
    skill = (ROOT / ".claude/skills/fix-item/SKILL.md").read_text(encoding="utf-8")
    assert "docs/requirements.md" in skill and "docs/architecture.md" in skill, "/fix-item does not read the rule"


def test_every_message_follows_the_simple_english_skill():
    """CLAUDE.md asks for the simple-english skill in every message to the user, with a Scout example for each technical
    word and a new explanation when the user does not understand. The skill is installed in the project."""
    rules = " ".join((ROOT / "CLAUDE.md").read_text(encoding="utf-8").split())
    for rule in ("Every message to the user follows", "`.claude/skills/simple-english/SKILL.md`", "answer first",
                 "short sentences", "everyday words", "with a Scout example before it is used",
                 "explains again, with an example"):
        assert rule in rules, f"CLAUDE.md does not say: {rule}"
    skill = (ROOT / ".claude/skills/simple-english/SKILL.md").read_text(encoding="utf-8")
    assert "## The Reply" in skill, "the skill has no rules for a message"
    lock = json.loads((ROOT / "skills-lock.json").read_text(encoding="utf-8"))
    assert lock["skills"]["simple-english"]["source"] == "AminBlg/SimpleEnglish", "the skill cannot be updated"
