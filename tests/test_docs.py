"""Tests for the documentation backlog (docs/backlog-docs.md)."""
import re
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent


def test_backlog_copy_button(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "t.md").write_text(
        "## Phase\n| 1 | D1 | p | r | b | f | c | d | u |  | Open |\n", encoding="utf-8")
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



def _backlog_ids(path):
    return re.findall(r"^\| \d+ \| ([A-Z][A-Z0-9.]*) \|", path.read_text(encoding="utf-8"), re.M)


def _grep(command):
    """Run `grep -n "<text>" <files>` in Python: the same output on Windows, which has no grep."""
    args = shlex.split(command)
    assert args[:2] == ["grep", "-n"] and len(args) == 4, f"unexpected grep command: {command}"
    text, files = args[2], args[3]
    return "".join(f"{path.relative_to(ROOT).as_posix()}:{n}:{line}\n"
                   for path in sorted(ROOT.glob(files))
                   for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if text in line)


def test_fix_item_reads_all_backlogs():
    """/fix-item finds every line of every docs/backlog*.md; no guidance names only docs/backlog.md."""
    skill = (ROOT / ".claude" / "skills" / "fix-item" / "SKILL.md").read_text(encoding="utf-8")
    grep = re.search(r"`(grep [^`]*\$ARGUMENTS[^`]*)`", skill)
    assert grep, "no grep command with $ARGUMENTS in the skill"
    backlogs = sorted((ROOT / "docs").glob("backlog*.md"))
    assert len(backlogs) >= 2
    for backlog in backlogs:
        ids = _backlog_ids(backlog)
        assert ids, f"no lines in {backlog.name}"
        for issue in ids:
            out = _grep(grep.group(1).replace("$ARGUMENTS", issue))
            assert f"docs/{backlog.name}:" in out and f"| {issue} |" in out, \
                f"/fix-item {issue} does not find its line in {backlog.name}"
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
