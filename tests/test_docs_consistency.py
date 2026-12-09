"""Tests that the docs agree with each other: the backlogs (docs/backlog/) and the guidance that reads them."""
import html
import json
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent


def _claude_docs():
    """The .md files under .claude/, without other tickets' worktrees (.claude/worktrees/)."""
    worktrees = ROOT / ".claude" / "worktrees"
    return sorted(p for p in (ROOT / ".claude").rglob("*.md") if worktrees not in p.parents)


def test_backlog_copy_button(tmp_path):
    docs = tmp_path / "docs"
    (docs / "backlog").mkdir(parents=True)
    (docs / "backlog" / "index.md").write_text("<!-- t -->\n## Phase\n|  | D1 | p: b | Open |  |\n", encoding="utf-8")
    (docs / "backlog" / "D1.md").write_text("|  | D1 | p | r | b | f | c | d | u |  | Open |\n", encoding="utf-8")
    script = tmp_path / "scripts" / "make_backlog_html.py"
    script.parent.mkdir()
    script.write_text((ROOT / "scripts" / "make_backlog_html.py").read_text(encoding="utf-8"), encoding="utf-8")
    subprocess.run([sys.executable, str(script), "t"], check=True, capture_output=True)
    page = (docs / "t.html").read_text(encoding="utf-8")
    copy = re.search(r"function copyCmd\(btn\)\{.*?\n(?=function |\[q)", page, re.S)
    assert copy, "no copyCmd function"
    body = copy.group(0)
    # "Copied" only after the clipboard write succeeds, with a fallback when it is blocked
    assert ".then(" in body and "Select + Ctrl+C" in body
    assert "execCommand('copy')" in page
    assert "setTimeout" in body


def test_viewer_subtask_without_parent_above(tmp_path):
    """A subtask line with its parent line above it is shown under that parent; any other subtask line is shown
    as its own card, in its own phase, with its label."""
    docs = tmp_path / "docs"
    (docs / "backlog").mkdir(parents=True)
    (docs / "backlog" / "index.md").write_text(
        "<!-- t -->\n## A\n| S4.A1 | P1 | p: b |  |  |\n## B\n|  | S4 | p: b |  |  |\n| S4.A2 | P2 | p: b |  |  |\n",
        encoding="utf-8")
    for n, iid in (("S4.A1", "P1"), ("", "S4"), ("S4.A2", "P2")):
        (docs / "backlog" / f"{iid}.md").write_text(f"| {n} | {iid} | p | r | b | f | c | d | u |  |  |\n",
                                                    encoding="utf-8")
    script = tmp_path / "scripts" / "make_backlog_html.py"
    script.parent.mkdir()
    script.write_text((ROOT / "scripts" / "make_backlog_html.py").read_text(encoding="utf-8"), encoding="utf-8")
    run = subprocess.run([sys.executable, str(script), "t"], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-300:]
    rows = json.loads(re.search(r"const ROWS=(.*);\n", (docs / "t.html").read_text(encoding="utf-8")).group(1))
    assert [(r["n"], r["id"], r["phase"], [s["id"] for s in r["subs"]]) for r in rows] == \
        [("S4.A1", "P1", "A", []), ("1", "S4", "B", ["P2"])]



def test_viewer_v_subtask_under_its_parent(tmp_path):
    """A `V<n>.<m>` line is shown under `V<n>` when that line is above it, grouped by the `### ` heading
    above its table, with no # number; with no parent above, it is its own card."""
    docs = tmp_path / "docs"
    (docs / "backlog").mkdir(parents=True)
    (docs / "backlog" / "index.md").write_text(
        "<!-- t -->\n## A\n|  | V7.1 | t | Open |  |\n|  | V8 | t | Open |  |\n|  | V9 | t | Open |  |\n"
        "### V8 subtasks\n|  | V8.1 | t | Done |  |\n|  | V8.2 | t | Open |  |\n", encoding="utf-8")
    for iid, state in (("V7.1", ""), ("V8", ""), ("V9", ""), ("V8.1", "Done"), ("V8.2", "")):
        (docs / "backlog" / f"{iid}.md").write_text(f"|  | {iid} | p | r | b | f | c | d | u |  | {state} |\n",
                                                    encoding="utf-8")
    script = tmp_path / "scripts" / "make_backlog_html.py"
    script.parent.mkdir()
    script.write_text((ROOT / "scripts" / "make_backlog_html.py").read_text(encoding="utf-8"), encoding="utf-8")
    run = subprocess.run([sys.executable, str(script), "t"], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-300:]
    rows = json.loads(re.search(r"const ROWS=(.*);\n", (docs / "t.html").read_text(encoding="utf-8")).group(1))
    assert [(r["n"], r["id"], [(s["n"], s["id"], s["group"], s["done"]) for s in r["subs"]]) for r in rows] == \
        [("1", "V7.1", []), ("2", "V8", [("", "V8.1", "V8 subtasks", True), ("", "V8.2", "V8 subtasks", False)]),
         ("3", "V9", [])]


def _item_cells(line):
    """The 11 cells of a backlog item row, or None for any other line."""
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    if not line.startswith("|") or len(cells) != 11 or cells[0] == "#" or cells[0].startswith("---"):
        return None
    return cells


LABEL = re.compile(r"|F\d+|S\d+\.[A-Z]?\d+")


def _index_cells(line):
    """The 5 cells of an item's index line (#, ID, title, status, depends on), or None for any other line.
    The # cell is empty, or holds a feature or a subtask label."""
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    if not line.startswith("|") or len(cells) != 5 or not LABEL.fullmatch(cells[0]):
        return None
    return cells


def _row(issue):
    """The cells of an item's row, the last line of docs/backlog/<ID>.md."""
    return _item_cells((ROOT / "docs" / "backlog" / f"{issue}.md").read_text(encoding="utf-8").splitlines()[-1])


def _sections():
    """Each backlog's lines in docs/backlog/index.md, by the name of its `<!-- <name> -->` line."""
    sections = {}
    for line in (ROOT / "docs" / "backlog" / "index.md").read_text(encoding="utf-8").splitlines():
        mark = re.fullmatch(r"<!-- (\S+) -->", line)
        if mark:
            name = mark.group(1)
            sections[name] = []
        elif sections:
            sections[name].append(line)
    return sections


def test_each_item_written_once():
    """Each item is written once, in docs/backlog/: its file <ID>.md and its index line, which hold the same
    #, ID, status and depends on. No docs/backlog*.md, no split_backlog.py, and no guidance names them."""
    folder = ROOT / "docs" / "backlog"
    assert not sorted((ROOT / "docs").glob("backlog*.md")), "docs/backlog*.md still exist"
    assert not (ROOT / "scripts" / "split_backlog.py").exists(), "scripts/split_backlog.py still exists"
    index, other = {}, []
    for line in (folder / "index.md").read_text(encoding="utf-8").splitlines():
        cells = _index_cells(line)
        if not cells:
            other.append(line)
            continue
        assert cells[1] not in index, f"{cells[1]} is twice in index.md"
        index[cells[1]] = cells
    files = sorted(p.stem for p in folder.glob("*.md") if p.name != "index.md")
    assert files == sorted(index), f"item files without an index line, or index lines without a file: " \
        f"{sorted(set(files) ^ set(index))}"
    for issue, (num, _, _, status, depends) in index.items():
        row = _row(issue)
        assert row and [row[0], row[1], row[10], row[9]] == [num, issue, status, depends], \
            f"{issue}: its file and its index line differ"
    gone = re.compile(r"backlog[-*a-z]*\.md|split_backlog")
    guidance = [ROOT / "CLAUDE.md", ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md")),
                *_claude_docs(), *sorted((ROOT / "scripts").glob("*.py"))]
    for doc in guidance:
        for n, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
            assert not gone.search(line), f"{doc.relative_to(ROOT)}:{n} names a deleted file: {line}"
    for line in other:
        assert not gone.search(line), f"docs/backlog/index.md names a deleted file: {line}"


def test_order_is_line_position():
    """The order of a backlog is the position of the line in index.md: no order number is written, in an
    index line or in a ticket file. The # cell is empty, or holds a subtask label (S4.A1) or a feature
    label (F1)."""
    wrong = []
    for name, lines in _sections().items():
        for cells in map(_index_cells, lines):
            if not cells:
                continue
            if not LABEL.fullmatch(cells[0]):
                wrong.append(f"docs/backlog/index.md, backlog {name}: {cells[1]} line holds # {cells[0]}")
            row = _row(cells[1])
            if not (row and LABEL.fullmatch(row[0])):
                wrong.append(f"docs/backlog/{cells[1]}.md: its row holds # {row[0] if row else None}")
    assert not wrong, f"{len(wrong)} order numbers are written: {wrong[:5]}"


def test_backlog_viewer_filters_lines_to_be_tested(tmp_path):
    """A line whose Status is `To be tested` is marked in the page and has its own filter, apart from Open and Done."""
    docs = tmp_path / "docs"
    (docs / "backlog").mkdir(parents=True)
    (docs / "backlog" / "index.md").write_text(
        "<!-- t -->\n## Phase\n|  | D1 | p: b | To be tested |  |\n|  | D2 | p: b |  |  |\n|  | D3 | p: b | Done |  |\n", encoding="utf-8")
    for n, state in (("D1", "To be tested"), ("D2", ""), ("D3", "Done")):
        (docs / "backlog" / f"{n}.md").write_text(f"|  | {n} | p | r | b | f | c | d | u |  | {state} |\n", encoding="utf-8")
    script = tmp_path / "scripts" / "make_backlog_html.py"
    script.parent.mkdir()
    script.write_text((ROOT / "scripts" / "make_backlog_html.py").read_text(encoding="utf-8"), encoding="utf-8")
    subprocess.run([sys.executable, str(script), "t"], check=True, capture_output=True)
    page = (docs / "t.html").read_text(encoding="utf-8")
    rows = json.loads(re.search(r"const ROWS=(.*);\n", page).group(1))
    assert {r["id"]: (r["tested"], r["done"]) for r in rows} == {"D1": (True, False), "D2": (False, False), "D3": (False, True)}
    assert '<option value="testing">To be tested</option>' in page
    assert "st.value==='open'&&(r.done||r.tested)" in page and "st.value==='testing'&&!r.tested" in page


def _plain(text, page):
    """Cell text without its markup: the viewer's <b>/<code> and HTML escapes, or the backlog's ** and `."""
    if page:
        return html.unescape(re.sub(r"</?(?:b|code)>", "", text))
    return re.sub(r"`(.+?)`", r"\1", re.sub(r"\*\*(.+?)\*\*", r"\1", text))


def test_viewer_reads_split_backlog(tmp_path):
    """make_backlog_html.py <name> builds docs/<name>.html from docs/backlog/ alone: the section of index.md
    after `<!-- <name> -->`, each item's row read from its item file. The page holds every line of that
    section: same cells, same phase, and as its # the position of the line (a label keeps its own; a `V<n>.<m>`
    line under its `V<n>` line has none)."""
    docs, scripts = tmp_path / "docs", tmp_path / "scripts"
    scripts.mkdir()
    shutil.copytree(ROOT / "docs" / "backlog", docs / "backlog")
    (scripts / "make_backlog_html.py").write_text(
        (ROOT / "scripts" / "make_backlog_html.py").read_text(encoding="utf-8"), encoding="utf-8")
    fields = ("rule", "bug", "fix", "check", "data", "unit")
    sections = _sections()
    assert len(sections) >= 3
    for name, lines in sections.items():
        expected, phase, rank, ids = [], "", 0, set()
        for line in lines:
            phase = line[3:].strip() if line.startswith("## ") else phase
            index = _index_cells(line)
            if index:
                cells = _row(index[1])
                parent = re.fullmatch(r"(V\d+)\.\d+", index[1])
                under = bool(parent) and parent.group(1) in ids
                ids.add(index[1])
                rank += not index[0] and not under
                expected.append((index[0] or ("" if under else str(rank)), *cells[1:3], phase,
                                 *(_plain(c, False) for c in cells[3:9]), cells[9], cells[10] or "Open"))
        run = subprocess.run([sys.executable, str(scripts / "make_backlog_html.py"), name], capture_output=True, text=True)
        assert run.returncode == 0, f"{name}: {run.stderr[-300:]}"
        page = (docs / f"{name}.html").read_text(encoding="utf-8")
        rows = json.loads(re.search(r"const ROWS=(.*);\n", page).group(1))
        shown = [(r["n"], r["id"], r["plugin"], r["phase"], *(_plain(r[f], True) for f in fields), r["after"], r["state"])
                 for row in rows for r in [row, *row["subs"]]]
        assert expected, f"no lines in backlog {name}"
        assert sorted(shown) == sorted(expected), f"{name}.html does not hold the lines of backlog {name}"


def test_viewer_marks_mvp_version_2_lines(tmp_path):
    """A backlog page marks each line of its `## MVP Version 2.0` section `v2`, every other line not, and holds
    the select All / MVP / Version 2.0 that filters on it."""
    docs, scripts = tmp_path / "docs", tmp_path / "scripts"
    scripts.mkdir()
    shutil.copytree(ROOT / "docs" / "backlog", docs / "backlog")
    (scripts / "make_backlog_html.py").write_text(
        (ROOT / "scripts" / "make_backlog_html.py").read_text(encoding="utf-8"), encoding="utf-8")
    run = subprocess.run([sys.executable, str(scripts / "make_backlog_html.py"), "backlog"], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-300:]
    page = (docs / "backlog.html").read_text(encoding="utf-8")
    rows = json.loads(re.search(r"const ROWS=(.*);\n", page).group(1))
    shown = [r for row in rows for r in [row, *row["subs"]]]
    assert any(r["v2"] for r in shown) and not all(r["v2"] for r in shown)
    assert all(r["v2"] == (r["phase"] == "MVP Version 2.0") for r in shown)
    assert re.search(r'<select id="mvp"><option value="">All</option><option value="mvp">MVP</option>'
                     r'<option value="v2">Version 2.0</option></select>', page)


def _grep(command):
    """Run `grep -n|-l "<text>" <files>` in Python: the same output on Windows, which has no grep."""
    args = shlex.split(command)
    assert args[0] == "grep" and args[1] in ("-n", "-l") and len(args) == 4, f"unexpected grep command: {command}"
    text, files = args[2], args[3]
    hits = [(path.relative_to(ROOT).as_posix(), n, line)
            for path in sorted(ROOT.glob(files))
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if text in line]
    if args[1] == "-l":
        return "".join(f"{path}\n" for path in dict.fromkeys(path for path, _, _ in hits))
    return "".join(f"{path}:{n}:{line}\n" for path, n, line in hits)


def test_fix_item_reads_all_backlogs():
    """/fix-item finds, for every item of docs/backlog/index.md, its index line, its item file and its
    backlog name (the last `<!-- <name> -->` line above its index line), and rebuilds that backlog's page."""
    skill = (ROOT / ".claude" / "skills" / "fix-item" / "SKILL.md").read_text(encoding="utf-8")
    greps = re.findall(r"`(grep [^`]*)`", skill)
    index = next((g for g in greps if "$ARGUMENTS" in g and g.startswith("grep -n")
                  and g.endswith("docs/backlog/index.md")), None)
    names = next((g for g in greps if '"<!-- "' in g and g.startswith("grep -n")
                  and g.endswith("docs/backlog/index.md")), None)
    assert index, "no grep -n of docs/backlog/index.md with $ARGUMENTS in the skill"
    assert names, "no grep -n of the <!-- <name> --> lines of docs/backlog/index.md in the skill"
    assert "`docs/backlog/$ARGUMENTS.md`" in skill, "the skill does not read the item file"
    marks = [(int(n), name) for n, name in re.findall(r"^docs/backlog/index\.md:(\d+):<!-- (\S+) -->$", _grep(names), re.M)]
    assert sorted(name for _, name in marks) == sorted(_sections()), "the grep does not find every backlog name"
    for name, lines in _sections().items():
        ids = [cells[1] for cells in map(_index_cells, lines) if cells]
        assert ids, f"no lines in backlog {name}"
        for issue in ids:
            found = re.search(rf"^docs/backlog/index\.md:(\d+):\|[^|]*\| {re.escape(issue)} \|",
                              _grep(index.replace("$ARGUMENTS", issue)), re.M)
            assert found, f"/fix-item {issue} does not find its index line"
            assert (ROOT / "docs" / "backlog" / f"{issue}.md").is_file(), f"no docs/backlog/{issue}.md"
            above = [mark for n, mark in marks if n < int(found.group(1))]
            assert above and above[-1] == name, f"/fix-item {issue} does not find its backlog {name}"
    # The view is rebuilt for the item's own backlog
    assert re.search(r"make_backlog_html\.py <name>", skill), "the skill rebuilds only docs/backlog.html"
    guidance = [ROOT / "CLAUDE.md", ROOT / "README.md", *_claude_docs()]
    for doc in guidance:
        for n, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"make_backlog_html\.py`", line):
                raise AssertionError(f"{doc.relative_to(ROOT)}:{n} rebuilds only docs/backlog.html: {line}")


def test_build_item_reads_vercel_backlog():
    """/build-item finds, for every item of backlog backlog-vercel, its index line (below
    `<!-- backlog-vercel -->`) and its item file, and rebuilds that backlog's page."""
    skill = (ROOT / ".claude" / "skills" / "build-item" / "SKILL.md").read_text(encoding="utf-8")
    greps = re.findall(r"`(grep [^`]*)`", skill)
    index = next((g for g in greps if "$ARGUMENTS" in g and g.startswith("grep -n")
                  and g.endswith("docs/backlog/index.md")), None)
    assert index, "no grep -n of docs/backlog/index.md with $ARGUMENTS in the skill"
    assert "`docs/backlog/$ARGUMENTS.md`" in skill, "the skill does not read the item file"
    lines = (ROOT / "docs" / "backlog" / "index.md").read_text(encoding="utf-8").splitlines()
    marks = [n for n, line in enumerate(lines, 1) if re.fullmatch(r"<!-- \S+ -->", line)]
    start = lines.index("<!-- backlog-vercel -->") + 1
    end = next((n for n in marks if n > start), len(lines) + 1)
    ids = [cells[1] for cells in map(_index_cells, _sections()["backlog-vercel"]) if cells]
    assert ids, "no lines in backlog backlog-vercel"
    for issue in ids:
        found = re.search(rf"^docs/backlog/index\.md:(\d+):\|[^|]*\| {re.escape(issue)} \|",
                          _grep(index.replace("$ARGUMENTS", issue)), re.M)
        assert found, f"/build-item {issue} does not find its index line"
        assert start < int(found.group(1)) < end, f"/build-item {issue} finds a line outside backlog-vercel"
        assert (ROOT / "docs" / "backlog" / f"{issue}.md").is_file(), f"no docs/backlog/{issue}.md"
    assert "make_backlog_html.py backlog-vercel" in skill, "the skill does not rebuild backlog-vercel's page"


def test_viewer_command_per_backlog(tmp_path):
    """Each card of backlog backlog-vercel's page copies `/build-item <ID>`; the other backlogs' cards
    copy `/fix-item <ID>`."""
    docs, scripts = tmp_path / "docs", tmp_path / "scripts"
    scripts.mkdir()
    shutil.copytree(ROOT / "docs" / "backlog", docs / "backlog")
    (scripts / "make_backlog_html.py").write_text(
        (ROOT / "scripts" / "make_backlog_html.py").read_text(encoding="utf-8"), encoding="utf-8")
    for name in _sections():
        subprocess.run([sys.executable, str(scripts / "make_backlog_html.py"), name], check=True, capture_output=True)
        rows = json.loads(re.search(r"const ROWS=(.*);\n", (docs / f"{name}.html").read_text(encoding="utf-8")).group(1))
        skill = "/build-item " if name == "backlog-vercel" else "/fix-item "
        for r in (r for row in rows for r in [row, *row["subs"]]):
            assert r["cmd"] == skill + r["id"], f"{name}.html: {r['id']} copies {r['cmd']}"


def test_live_test_profile():
    """The live-test profile is written once, in testing.md; backlog rows only give the test data."""
    assert "Every live test runs on the profile `SG_test`" in (
        ROOT / ".claude" / "rules" / "testing.md").read_text(encoding="utf-8")
    lines = _sections()["backlog"]
    header = next(line for line in lines if line.startswith("| **Test live** |"))
    assert "SG_test" not in header
    rows = [_row(cells[1]) for cells in map(_index_cells, lines) if cells and not cells[0]]
    wrong = [f"{cells[1]}: {cells[7][:60]}" for cells in rows if re.search(r"[Pp]rofiles? \*\*\w+\*\*", cells[7])]
    assert not wrong, f"{len(wrong)} live tests name a profile: {wrong[:5]}"


def test_backlog_lines_name_their_requirement():
    """Every line of backlog `backlog` names the requirements.md section or architecture.md it comes from,
    and /fix-item reads it."""
    req = (ROOT / "docs" / "requirements.md").read_text(encoding="utf-8")
    sections = set(re.findall(r"^### (R\d+) ", req, re.M)) | {f"§{n}" for n in re.findall(r"^## (\d+)\. ", req, re.M)}
    lines = _sections()["backlog"]
    template = next(line for line in lines if line.startswith("| **Requirement** |"))
    assert "requirements.md" in template and "architecture.md" in template, "the template does not ask for the section"
    wrong = []
    for cells in (_row(index[1]) for index in map(_index_cells, lines) if index):
        named = re.findall(r"\bR\d+\b|§\d+", cells[3])
        if not (named or "architecture.md" in cells[3]) or any(s not in sections for s in named):
            wrong.append(f"{cells[1]}: {cells[3][:60]}")
    assert not wrong, f"{len(wrong)} lines name no existing section: {wrong}"
    skill = (ROOT / ".claude" / "skills" / "fix-item" / "SKILL.md").read_text(encoding="utf-8")
    assert "docs/requirements.md" in skill and "docs/architecture.md" in skill, "/fix-item does not read the rule"
