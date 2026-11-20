import importlib.util
import sqlite3
import sys
from pathlib import Path

import pytest

import db
import turso_db

ROOT = Path(__file__).parent.parent


def load(monkeypatch=None):
    spec = importlib.util.spec_from_file_location("generate_viewer", ROOT / "scripts" / "generate_viewer.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if monkeypatch:   # the test's own profiles, never the local config/config.yaml
        monkeypatch.setattr(mod, "load_config", lambda: {"profiles": {"colombiana": {}, "SG_test": {}}})
    return mod


def add_jobs(tmp_path, monkeypatch):
    conn = sqlite3.connect(tmp_path / "t.db")
    conn.executescript(db.SCHEMA)
    for h, prof, title in (("h1", "SG", "Secret SG job"), ("h2", "colombiana", "Auxiliar administrativo")):
        db.upsert_job(conn, {"dedup_hash": h, "profile": prof, "source": "reed", "external_id": h,
                             "title": title, "date_found": "2026-09-26"})
        conn.execute("UPDATE jobs SET notes = ? WHERE dedup_hash = ?", (f"notes of {prof}", h))
    conn.commit()
    conn.close()

    def connect(*_args, **_kwargs):
        c = sqlite3.connect(tmp_path / "t.db")
        c.row_factory = sqlite3.Row
        return c
    monkeypatch.setattr(turso_db, "connect", connect)


def test_a_profiles_viewer_holds_only_that_profiles_jobs(tmp_path, monkeypatch):
    add_jobs(tmp_path, monkeypatch)
    mod = load(monkeypatch)
    monkeypatch.setattr(mod, "VIEWER_DIR", tmp_path / "viewer")
    (tmp_path / "viewer").mkdir()
    (tmp_path / "viewer" / "template.html").write_text(
        "<title>__PROFILE__</title><script>const JOBS = __JOBS_DATA__;</script>__GENERATED_AT__", encoding="utf-8")
    monkeypatch.setattr(mod, "TEMPLATE_PATH", tmp_path / "viewer" / "template.html")
    monkeypatch.setattr(sys, "argv", ["generate_viewer.py", "--profile", "colombiana"])
    mod.main()
    html = (tmp_path / "viewer" / "scout_viewer_colombiana.html").read_text(encoding="utf-8")
    assert "Auxiliar administrativo" in html and "notes of colombiana" in html
    assert "Secret SG job" not in html and "notes of SG" not in html      # nothing of the other profile
    assert "<title>colombiana</title>" in html
    assert not (tmp_path / "viewer" / "scout_viewer.html").exists()


def test_a_profile_without_jobs_gives_no_file_and_says_what_to_run(tmp_path, monkeypatch, capsys):
    add_jobs(tmp_path, monkeypatch)
    mod = load(monkeypatch)
    monkeypatch.setattr(mod, "VIEWER_DIR", tmp_path / "viewer")
    monkeypatch.setattr(sys, "argv", ["generate_viewer.py", "--profile", "SG_test"])
    with pytest.raises(SystemExit):
        mod.main()
    assert "daily.py --profile SG_test" in capsys.readouterr().out


def test_the_viewer_needs_a_profile(monkeypatch):
    mod = load()
    monkeypatch.setattr(sys, "argv", ["generate_viewer.py"])
    with pytest.raises(SystemExit) as exc:
        mod.main()
    assert exc.value.code == 2
