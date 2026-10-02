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
