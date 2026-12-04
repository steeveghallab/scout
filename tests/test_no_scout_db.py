"""Turso is the only database (requirements §6.5): no file of src/ or scripts/ names data/scout.db."""

from pathlib import Path

ROOT = Path(__file__).parent.parent

# The laptop's database, its dump and restore, its HTML viewer and its stage script, replaced by Turso and the site.
REMOVED = ("scout.db", "scout_dump", "build_jobs_db", "db_dump", "db_restore", "generate_viewer", "scout_viewer",
           "viewer/template.html", "set_job_stage")


def test_no_script_names_scout_db():
    files = [p for folder in ("src", "scripts") for p in (ROOT / folder).rglob("*.py")]
    named = [str(p.relative_to(ROOT)) for p in files if "scout.db" in p.read_text(encoding="utf-8")]
    assert named == []


def test_no_file_names_a_removed_script():
    files = [p for folder in ("src", "scripts", "config", "site/app", "site/lib") for p in (ROOT / folder).rglob("*")
             if p.is_file() and p.suffix in (".py", ".yaml", ".ts", ".tsx", ".css") and not p.name.endswith(".test.ts")]
    files += [ROOT / "docs" / "requirements.md", ROOT / "CLAUDE.md"]
    named = [f"{p.relative_to(ROOT)}: {name}" for p in files for name in REMOVED
             if name in p.read_text(encoding="utf-8")
             and not (p.name == "requirements.md" and name == "scout.db")]   # §6.5 states the rule by its name
    assert named == []
    assert not (ROOT / "viewer").exists()
