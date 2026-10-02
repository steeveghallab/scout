"""Tests for the documentation backlog (docs/backlog-docs.md)."""
import re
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


def test_search_skips_generated_html():
    """Searches skip the generated views in docs/; each view has its .md source; reading by path stays possible."""
    views = sorted((ROOT / "docs").glob("*.html"))
    assert views, "no generated view in docs/"
    for view in views:
        assert view.with_suffix(".md").exists(), f"{view.name} has no .md source"
    hits = subprocess.run(["rg", "-l", "fix-item", "docs"], cwd=ROOT, capture_output=True, text=True).stdout
    assert ".html" not in hits, f"search reaches a generated view:\n{hits}"
    assert "backlog-docs.md" in hits
    assert ".html" in subprocess.run(["rg", "-l", "--no-ignore", "fix-item", "docs"], cwd=ROOT,
                                     capture_output=True, text=True).stdout


def _backlog_ids(path):
    return re.findall(r"^\| \d+ \| ([A-Z][A-Z0-9.]*) \|", path.read_text(encoding="utf-8"), re.M)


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
            out = subprocess.run(grep.group(1).replace("$ARGUMENTS", issue), shell=True, cwd=ROOT,
                                 capture_output=True, text=True).stdout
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
