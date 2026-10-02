import fnmatch
import json
from pathlib import Path

ROOT = Path(__file__).parent.parent


def test_claude_never_reads_generated_html():
    """Claude's settings deny reading docs/*.html (searches and Read); exceptions are listed in readExceptions."""
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    deny = settings.get("permissions", {}).get("deny", [])
    assert "Read(docs/*.html)" in deny, f"no Read(docs/*.html) in permissions.deny: {deny}"
    exceptions = settings.get("readExceptions")
    assert isinstance(exceptions, list), "readExceptions missing from .claude/settings.json"
    views = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "docs").glob("*.html"))
    assert views, "no generated view in docs/"
    for view in views:
        if view not in exceptions:
            assert fnmatch.fnmatch(view, "docs/*.html"), f"{view} is not covered by the deny rule"
