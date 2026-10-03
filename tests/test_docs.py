"""Tests for the documentation backlog (docs/backlog-docs.md)."""
import html
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent


def test_backlog_copy_button(tmp_path):
    docs = tmp_path / "docs"
    (docs / "backlog").mkdir(parents=True)
    (docs / "backlog" / "index.md").write_text("<!-- t -->\n## Phase\n| 1 | D1 | p: b | Open |  |\n", encoding="utf-8")
    (docs / "backlog" / "D1.md").write_text("| 1 | D1 | p | r | b | f | c | d | u |  | Open |\n", encoding="utf-8")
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



def _item_cells(line):
    """The 11 cells of a backlog item row, or None for any other line."""
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    if not line.startswith("|") or len(cells) != 11 or cells[0] == "#" or cells[0].startswith("---"):
        return None
    return cells


def test_backlog_split_sizes(tmp_path):
    """split_backlog.py gives each item of every docs/backlog*.md its own small file holding its row
    unchanged; index.md holds each backlog in turn, after a line naming its file (<!-- backlog-docs -->),
    every item row replaced by one line: #, ID, title, status, depends on. An ID in two backlogs stops it."""
    docs = tmp_path / "docs"
    docs.mkdir()
    sources = sorted((ROOT / "docs").glob("backlog*.md"))
    assert len(sources) >= 3
    for source in sources:
        (docs / source.name).write_text(source.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    script = tmp_path / "scripts" / "split_backlog.py"
    script.parent.mkdir()
    script.write_text((ROOT / "scripts" / "split_backlog.py").read_text(encoding="utf-8"), encoding="utf-8")
    subprocess.run([sys.executable, str(script)], check=True, capture_output=True)
    out = docs / "backlog"
    lines = [line for source in sources
             for line in [f"<!-- {source.stem} -->", *source.read_text(encoding="utf-8").splitlines()]]
    items = [cells for cells in map(_item_cells, lines) if cells]
    assert sorted(p.name for p in out.iterdir()) == sorted([f"{c[1]}.md" for c in items] + ["index.md"])
    for line, cells in ((line, _item_cells(line)) for line in lines):
        if cells:
            item = out / f"{cells[1]}.md"
            assert line in item.read_text(encoding="utf-8").splitlines(), f"{cells[1]}: row changed"
            assert item.stat().st_size <= 3072, f"{cells[1]}.md is {item.stat().st_size} bytes"
    index = (out / "index.md").read_text(encoding="utf-8").splitlines()
    assert len(index) == len(lines)
    for i, (line, entry) in enumerate(zip(lines, index), 1):
        cells = _item_cells(line)
        if cells:
            num, issue, title, status, depends = [c.strip() for c in entry.strip().strip("|").split("|")]
            assert [num, issue, status, depends] == [cells[0], cells[1], cells[10], cells[9]], f"line {i}: {entry}"
            assert title.startswith(cells[2] + ": ") and len(title) > len(cells[2]) + 2, f"line {i}: {entry}"
        elif line.startswith("| # | Issue |"):
            assert entry == "| # | ID | Title | Status | Depends on |", f"line {i}: {entry}"
        elif line.startswith("|---") and lines[i - 2].startswith("| # | Issue |"):
            assert entry == "|---|---|---|---|---|", f"line {i}: {entry}"
        else:
            assert entry == line, f"line {i}: other text changed"
    (docs / "backlog-copy.md").write_text(next(line for line in lines if _item_cells(line)) + "\n", encoding="utf-8")
    run = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
    assert run.returncode != 0 and "twice" in run.stderr, "an ID in two backlogs did not stop the split"


def _plain(text, page):
    """Cell text without its markup: the viewer's <b>/<code> and HTML escapes, or the backlog's ** and `."""
    if page:
        return html.unescape(re.sub(r"</?(?:b|code)>", "", text))
    return re.sub(r"`(.+?)`", r"\1", re.sub(r"\*\*(.+?)\*\*", r"\1", text))


def test_viewer_reads_split_backlog(tmp_path):
    """make_backlog_html.py <name> builds docs/<name>.html from docs/backlog/ alone: the section of index.md
    that split_backlog.py marks with <name>, each item's row read from its item file. The page holds the
    same lines as docs/<name>.md: same cells, same phase."""
    docs, scripts = tmp_path / "docs", tmp_path / "scripts"
    docs.mkdir()
    scripts.mkdir()
    for script in ("split_backlog.py", "make_backlog_html.py"):
        (scripts / script).write_text((ROOT / "scripts" / script).read_text(encoding="utf-8"), encoding="utf-8")
    sources = sorted((ROOT / "docs").glob("backlog*.md"))
    for source in sources:
        (docs / source.name).write_text(source.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    subprocess.run([sys.executable, str(scripts / "split_backlog.py")], check=True, capture_output=True)
    for source in sources:
        (docs / source.name).unlink()
    fields = ("rule", "bug", "fix", "check", "data", "unit")
    for source in sources:
        expected, phase = [], ""
        for line in source.read_text(encoding="utf-8").splitlines():
            phase = line[3:].strip() if line.startswith("## ") else phase
            cells = _item_cells(line)
            if cells and re.fullmatch(r"\d+|F\d+|S\d+\.[A-Z]?\d+", cells[0]):
                expected.append((*cells[:3], phase, *(_plain(c, False) for c in cells[3:9]), cells[9], cells[10] or "Open"))
        run = subprocess.run([sys.executable, str(scripts / "make_backlog_html.py"), source.stem], capture_output=True, text=True)
        assert run.returncode == 0, f"{source.stem}: {run.stderr[-300:]}"
        page = (docs / f"{source.stem}.html").read_text(encoding="utf-8")
        rows = json.loads(re.search(r"const ROWS=(.*);\n", page).group(1))
        shown = [(r["n"], r["id"], r["plugin"], r["phase"], *(_plain(r[f], True) for f in fields), r["after"], r["state"])
                 for row in rows for r in [row, *row["subs"]]]
        assert expected, f"no lines in {source.name}"
        assert sorted(shown) == sorted(expected), f"{source.stem}.html does not hold the lines of {source.name}"


def _backlog_ids(path):
    return re.findall(r"^\| \d+ \| ([A-Z][A-Z0-9.]*) \|", path.read_text(encoding="utf-8"), re.M)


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
    """/fix-item finds, for every line of every docs/backlog*.md, its index line, its item file and its
    backlog file; no guidance names only docs/backlog.md."""
    skill = (ROOT / ".claude" / "skills" / "fix-item" / "SKILL.md").read_text(encoding="utf-8")
    greps = re.findall(r"`(grep [^`]*\$ARGUMENTS[^`]*)`", skill)
    index = next((g for g in greps if g.startswith("grep -n") and g.endswith("docs/backlog/index.md")), None)
    source = next((g for g in greps if g.startswith("grep -l") and g.endswith("docs/backlog*.md")), None)
    assert index, "no grep -n of docs/backlog/index.md with $ARGUMENTS in the skill"
    assert source, "no grep -l of docs/backlog*.md with $ARGUMENTS in the skill"
    assert "`docs/backlog/$ARGUMENTS.md`" in skill, "the skill does not read the item file"
    backlogs = sorted((ROOT / "docs").glob("backlog*.md"))
    assert len(backlogs) >= 2
    for backlog in backlogs:
        ids = _backlog_ids(backlog)
        assert ids, f"no lines in {backlog.name}"
        for issue in ids:
            out = _grep(index.replace("$ARGUMENTS", issue))
            assert re.search(rf"^docs/backlog/index\.md:\d+:\| [^|]+ \| {re.escape(issue)} \|", out, re.M), \
                f"/fix-item {issue} does not find its index line"
            assert (ROOT / "docs" / "backlog" / f"{issue}.md").is_file(), f"no docs/backlog/{issue}.md"
            assert f"docs/{backlog.name}\n" in _grep(source.replace("$ARGUMENTS", issue)), \
                f"/fix-item {issue} does not find its backlog file {backlog.name}"
    # The view is rebuilt for the item's own backlog file
    assert re.search(r"make_backlog_html\.py <name>", skill), "the skill rebuilds only docs/backlog.html"
    guidance = [ROOT / "CLAUDE.md", ROOT / "README.md", *sorted((ROOT / ".claude").rglob("*.md"))]
    for doc in guidance:
        for n, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
            if "docs/backlog.md" in line and "docs/backlog*.md" not in line and "template" not in line:
                raise AssertionError(f"{doc.relative_to(ROOT)}:{n} names only docs/backlog.md: {line}")
            if re.search(r"make_backlog_html\.py`", line):
                raise AssertionError(f"{doc.relative_to(ROOT)}:{n} rebuilds only docs/backlog.html: {line}")


def test_live_test_profile():
    """The live-test profile is written once, in testing.md; backlog rows only give the test data."""
    assert "Profile `SG_test` for every live test" in (
        ROOT / ".claude" / "rules" / "testing.md").read_text(encoding="utf-8")
    text = (ROOT / "docs" / "backlog.md").read_text(encoding="utf-8")
    header = next(line for line in text.splitlines() if line.startswith("| **Test live** |"))
    assert "SG_test" not in header
    col, wrong = None, []
    for line in text.splitlines():
        if not line.startswith("|"):
            col = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if "Test live" in cells:
            col = cells.index("Test live")
            continue
        if col is None or not re.match(r"\d+$", cells[0]) or len(cells) <= col:
            continue
        if re.search(r"[Pp]rofiles? \*\*\w+\*\*", cells[col]):
            wrong.append(f"{cells[1]}: {cells[col][:60]}")
    assert not wrong, f"{len(wrong)} live tests name a profile: {wrong[:5]}"


def test_backlog_lines_name_their_requirement():
    """Every backlog.md line names the requirements.md section or architecture.md it comes from,
    and /fix-item reads it."""
    req = (ROOT / "docs" / "requirements.md").read_text(encoding="utf-8")
    sections = set(re.findall(r"^### (R\d+) ", req, re.M)) | {f"§{n}" for n in re.findall(r"^## (\d+)\. ", req, re.M)}
    text = (ROOT / "docs" / "backlog.md").read_text(encoding="utf-8")
    template = next(line for line in text.splitlines() if line.startswith("| **Requirement** |"))
    assert "requirements.md" in template and "architecture.md" in template, "the template does not ask for the section"
    wrong = []
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 11 or cells[1] == "Issue" or cells[0].startswith("---"):
            continue
        named = re.findall(r"\bR\d+\b|§\d+", cells[3])
        if not (named or "architecture.md" in cells[3]) or any(s not in sections for s in named):
            wrong.append(f"{cells[1]}: {cells[3][:60]}")
    assert not wrong, f"{len(wrong)} lines name no existing section: {wrong}"
    skill = (ROOT / ".claude" / "skills" / "fix-item" / "SKILL.md").read_text(encoding="utf-8")
    assert "docs/requirements.md" in skill and "docs/architecture.md" in skill, "/fix-item does not read the rule"
