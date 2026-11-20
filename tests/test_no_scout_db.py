"""Turso is the only database (requirements §6.5): no file of src/ or scripts/ names data/scout.db."""

from pathlib import Path

ROOT = Path(__file__).parent.parent


def test_no_script_names_scout_db():
    files = [p for folder in ("src", "scripts") for p in (ROOT / folder).rglob("*.py")]
    named = [str(p.relative_to(ROOT)) for p in files if "scout.db" in p.read_text(encoding="utf-8")]
    assert named == []
